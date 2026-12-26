import os
import shutil
import tempfile
import uuid
import asyncio
from pathlib import Path
from typing import List, Optional, Dict, Any
from datetime import datetime, timezone
import structlog
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.domain.models import (
    Repository,
    RepositorySource,
    Symbol,
    FileRecord,
    RiskFinding,
    ApiEndpoint,
    RepositoryVersion,
)
from app.domain.enums import SourceType, JobType, JobTrigger, JobStatus
from app.schemas.repository import RepositoryCreate
from app.infrastructure.git.clone_manager import clone_manager
from app.infrastructure.filesystem.archive import extractor as archive_extractor
from app.infrastructure.postgres.repositories.index_job_repository import IndexJobRepository

logger = structlog.get_logger(__name__)


class RepositoryService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create_repository(self, repo_in: RepositoryCreate) -> Repository:
        logger.bind(repo_name=repo_in.name)
        repo_id = uuid.uuid4()
        repo = Repository(
            id=repo_id,
            project_id=repo_in.project_id,
            name=repo_in.name,
        )
        source_url_str = str(repo_in.source_url or "https://github.com/repoGenome/backend")
        source = RepositorySource(
            id=uuid.uuid4(),
            repository_id=repo_id,
            source_type=repo_in.source_type or SourceType.GITHUB,
            source_url=source_url_str,
        )
        self.session.add(repo)
        self.session.add(source)
        await self.session.flush()

        job_repo = IndexJobRepository(self.session)
        job = await job_repo.create_job(
            repository_id=repo_id,
            job_type=JobType.FULL,
            trigger=JobTrigger.MANUAL,
            commit_sha=repo_in.branch or "head",
        )
        await self.session.commit()
        await self.session.refresh(repo)

        asyncio.create_task(
            self._background_index(repo_id, str(source_url_str), branch=repo_in.branch, job_id=job.id)
        )

        metrics = await self.get_repository_metrics(repo_id)
        repo.stats = metrics
        logger.info("Repository created", job_id=str(job.id))
        return repo

    async def create_repository_from_archive(
        self,
        name: str,
        archive_path: Path,
        extracted_dir: Path,
        branch: Optional[str] = None,
    ) -> Repository:
        archive_extractor.extract_zip(archive_path, extracted_dir)

        repo_id = uuid.uuid4()
        repo = Repository(id=repo_id, name=name)
        source = RepositorySource(
            id=uuid.uuid4(),
            repository_id=repo_id,
            source_type=SourceType.ARCHIVE,
            source_url=str(archive_path.name),
        )
        self.session.add(repo)
        self.session.add(source)
        await self.session.flush()

        job_repo = IndexJobRepository(self.session)
        job = await job_repo.create_job(
            repository_id=repo_id,
            job_type=JobType.FULL,
            trigger=JobTrigger.MANUAL,
            commit_sha=branch or "upload",
        )
        await self.session.commit()
        await self.session.refresh(repo)

        asyncio.create_task(
            self._background_index(
                repo_id,
                str(extracted_dir),
                branch=branch,
                job_id=job.id,
                cleanup_dir=extracted_dir,
            )
        )

        repo.stats = await self.get_repository_metrics(repo_id)
        logger.info("Repository created from ZIP archive", repo_id=str(repo_id), job_id=str(job.id))
        return repo

    async def _background_index(
        self,
        repo_id: uuid.UUID,
        source_url_str: str,
        branch: Optional[str] = None,
        job_id: Optional[uuid.UUID] = None,
        cleanup_dir: Optional[Path] = None,
    ) -> None:
        """Clone (if remote) and index the repository in the background."""
        from app.application.services.indexer import CodebaseIndexer
        from app.infrastructure.postgres.session import AsyncSessionLocal

        cloned_path = None
        target_dir = None
        try:
            async with AsyncSessionLocal() as bg_session:
                job_repo = IndexJobRepository(bg_session) if job_id else None
                if job_repo and job_id:
                    job = await job_repo.get(job_id)
                    if job and job.status == JobStatus.CANCELLED:
                        return
                    await job_repo.transition_status(job_id, JobStatus.CLONING)
                    await job_repo.update_progress(job_id, 15, "cloning", 0)
                    await bg_session.commit()

                if source_url_str.startswith(("http://", "https://", "git://", "git@")):
                    try:
                        cloned_path = await clone_manager.shallow_clone(
                            source_url_str,
                            branch=branch.strip() if branch and branch.strip() else "HEAD",
                        )
                        target_dir = str(cloned_path)
                    except Exception as clone_err:
                        logger.warning(
                            "Failed to clone remote repository",
                            url=source_url_str,
                            error=str(clone_err),
                        )
                        if job_repo and job_id:
                            await job_repo.fail_job(job_id, "CLONE_ERROR", str(clone_err)[:950])
                            await bg_session.commit()
                            return

                if not target_dir and os.path.exists(source_url_str) and os.path.isdir(source_url_str):
                    target_dir = source_url_str

                if target_dir and os.path.exists(target_dir):
                    if job_repo and job_id:
                        await job_repo.transition_status(job_id, JobStatus.PARSING)
                        await job_repo.update_progress(job_id, 45, "parsing", 0)
                        await bg_session.commit()

                    indexer = CodebaseIndexer(bg_session)
                    stats = await indexer.index_directory(repo_id, target_dir)

                    if job_repo and job_id:
                        files_count = int(stats.get("files", 0))
                        symbols_count = int(stats.get("symbols", 0))
                        deps_count = int(stats.get("dependencies", 0))
                        await job_repo.complete_job(
                            job_id=job_id,
                            symbols_extracted=symbols_count,
                            nodes_created=symbols_count,
                            edges_created=deps_count,
                        )
                        await job_repo.update_progress(job_id, 100, "completed", files_count)
                        await bg_session.commit()
                else:
                    logger.warning("Skipping background indexing: source unavailable", url=source_url_str)
                    if job_repo and job_id:
                        await job_repo.fail_job(
                            job_id,
                            "SOURCE_UNAVAILABLE",
                            f"Source unavailable: {source_url_str}",
                        )
                        await bg_session.commit()
        except Exception as e:
            logger.error("Background indexing failed", repo_id=str(repo_id), error=str(e))
            if job_id:
                try:
                    async with AsyncSessionLocal() as err_session:
                        job_repo = IndexJobRepository(err_session)
                        await job_repo.fail_job(job_id, "INDEX_ERROR", str(e)[:950])
                        await err_session.commit()
                except Exception:
                    pass
        finally:
            if cloned_path and os.path.exists(str(cloned_path)):
                try:
                    clone_manager.cleanup(cloned_path)
                except Exception:
                    pass
            if cleanup_dir and cleanup_dir.exists():
                shutil.rmtree(cleanup_dir, ignore_errors=True)

    async def list_repositories(self) -> List[Repository]:
        stmt = select(Repository).where(Repository.deleted_at.is_(None))
        result = await self.session.execute(stmt)
        repos = list(result.scalars().all())
        for r in repos:
            metrics = await self.get_repository_metrics(r.id)
            r.stats = metrics
        return repos

    async def get_repository(self, repo_id: uuid.UUID) -> Optional[Repository]:
        stmt = select(Repository).where(Repository.id == repo_id, Repository.deleted_at.is_(None))
        result = await self.session.execute(stmt)
        return result.scalars().first()

    async def soft_delete_repository(self, repo_id: uuid.UUID) -> bool:
        repo = await self.get_repository(repo_id)
        if repo:
            repo.deleted_at = datetime.now(timezone.utc)
            await self.session.commit()
            logger.info("Repository soft deleted", repo_id=str(repo_id))
            return True
        return False

    async def get_repository_metrics(self, repo_id: uuid.UUID) -> Dict[str, Any]:
        version_stmt = select(RepositoryVersion.id).where(RepositoryVersion.repository_id == repo_id)
        v_result = await self.session.execute(version_stmt)
        version_ids = list(v_result.scalars().all())

        if not version_ids:
            return {"repo_id": str(repo_id), "files": 0, "symbols": 0, "apis": 0, "risks": 0}

        file_count = (
            await self.session.execute(
                select(func.count(FileRecord.id)).where(FileRecord.repository_version_id.in_(version_ids))
            )
        ).scalar() or 0

        symbol_count = (
            await self.session.execute(
                select(func.count(Symbol.id)).where(Symbol.repository_version_id.in_(version_ids))
            )
        ).scalar() or 0

        api_count = (
            await self.session.execute(
                select(func.count(ApiEndpoint.id)).where(ApiEndpoint.repository_version_id.in_(version_ids))
            )
        ).scalar() or 0

        risk_count = (
            await self.session.execute(
                select(func.count(RiskFinding.id)).where(RiskFinding.repository_version_id.in_(version_ids))
            )
        ).scalar() or 0

        return {
            "repo_id": str(repo_id),
            "files": file_count,
            "symbols": symbol_count,
            "apis": api_count,
            "risks": risk_count,
        }
