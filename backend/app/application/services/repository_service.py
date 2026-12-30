import os
import uuid
import asyncio
from pathlib import Path
from typing import List, Optional, Dict, Any
from datetime import datetime, timezone
import structlog
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import or_, select, func
from app.domain.models import (
    Project,
    Repository,
    RepositorySource,
    RepositoryBranch,
    Symbol,
    FileRecord,
    RiskFinding,
    ApiEndpoint,
    RepositoryVersion,
)
from app.core.config import settings
from app.domain.enums import SourceType, JobType, JobTrigger
from app.schemas.repository import RepositoryCreate
from app.infrastructure.filesystem.archive import extractor as archive_extractor
from app.infrastructure.postgres.repositories.index_job_repository import IndexJobRepository
from app.application.services.pipeline_runner import run_index_pipeline_for_job

logger = structlog.get_logger(__name__)

# Hold strong references to fire-and-forget indexing tasks so GC cannot cancel them mid-run
_BACKGROUND_TASKS: set[asyncio.Task[None]] = set()


def _spawn_background_task(coro: Any) -> asyncio.Task[None]:
    task = asyncio.create_task(coro)
    _BACKGROUND_TASKS.add(task)
    task.add_done_callback(_BACKGROUND_TASKS.discard)
    return task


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
        source_url_str = repo_in.source_url
        source = RepositorySource(
            id=uuid.uuid4(),
            repository_id=repo_id,
            source_type=repo_in.source_type or SourceType.GITHUB,
            source_url=source_url_str,
        )
        self.session.add(repo)
        self.session.add(source)
        await self.session.flush()

        branch = (repo_in.branch or "").strip() or None
        if branch:
            self.session.add(RepositoryBranch(source_id=source.id, name=branch, is_default=True))

        job_repo = IndexJobRepository(self.session)
        job = await job_repo.create_job(
            repository_id=repo_id,
            job_type=JobType.FULL,
            trigger=JobTrigger.MANUAL,
            commit_sha="head",
        )
        await self.session.commit()
        await self.session.refresh(repo)

        repo.branch = branch
        repo.source_type = source.source_type
        _spawn_background_task(
            self._background_index(repo_id, str(source_url_str), branch=branch, job_id=job.id)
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
        project_id: Optional[uuid.UUID] = None,
    ) -> Repository:
        await asyncio.to_thread(archive_extractor.extract_zip, archive_path, extracted_dir)

        repo_id = uuid.uuid4()
        repo = Repository(id=repo_id, name=name, project_id=project_id)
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
            commit_sha="upload",
        )
        await self.session.commit()
        await self.session.refresh(repo)

        _spawn_background_task(
            self._background_index(
                repo_id,
                str(extracted_dir),
                branch=branch,
                job_id=job.id,
                cleanup_dir=extracted_dir,
            )
        )

        repo.source_type = SourceType.ARCHIVE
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
        """Run the 16-stage IndexPipeline for a newly connected repository."""
        if job_id is None:
            logger.warning("Skipping background indexing: missing job_id", repo_id=str(repo_id))
            return
        workspace = source_url_str if os.path.isdir(source_url_str) else None
        await run_index_pipeline_for_job(
            job_id=job_id,
            repository_id=repo_id,
            workspace_path=workspace,
            source_url=source_url_str if not workspace else None,
            branch=branch,
            cleanup_dir=cleanup_dir,
        )

    async def _attach_sources(self, repos: List[Repository]) -> None:
        # Only expose the source kind and branch, never local paths or credentialed URLs.
        by_id = {repo.id: repo for repo in repos}
        stmt = (
            select(RepositorySource.repository_id, RepositorySource.source_type, RepositoryBranch.name)
            .outerjoin(
                RepositoryBranch,
                (RepositoryBranch.source_id == RepositorySource.id)
                & RepositoryBranch.is_default.is_(True),
            )
            .where(RepositorySource.repository_id.in_(list(by_id)))
            .order_by(RepositorySource.created_at.desc())
        )
        for repo_id, kind, branch in await self.session.execute(stmt):
            repo = by_id.pop(repo_id, None)
            if repo is not None:
                repo.source_type = kind
                repo.branch = branch

    async def list_repositories(
        self,
        allowed_org_ids: Optional[set[uuid.UUID]] = None,
    ) -> List[Repository]:
        stmt = (
            select(Repository)
            .outerjoin(Project, Repository.project_id == Project.id)
            .where(Repository.deleted_at.is_(None))
        )
        if allowed_org_ids is not None:
            if settings.app_env != "development":
                stmt = stmt.where(Project.organization_id.in_(list(allowed_org_ids)))
            elif allowed_org_ids:
                stmt = stmt.where(
                    or_(
                        Repository.project_id.is_(None),
                        Project.organization_id.in_(list(allowed_org_ids)),
                    )
                )
            else:
                stmt = stmt.where(Repository.project_id.is_(None))
        result = await self.session.execute(stmt)
        repos = list(result.scalars().all())
        if not repos:
            return []
        await self._attach_sources(repos)
        metrics_map = await self.get_metrics_batch([r.id for r in repos])
        for r in repos:
            r.stats = metrics_map.get(
                r.id,
                {"repo_id": str(r.id), "files": 0, "symbols": 0, "apis": 0, "risks": 0},
            )
        return repos

    async def get_repository(self, repo_id: uuid.UUID) -> Optional[Repository]:
        stmt = select(Repository).where(Repository.id == repo_id, Repository.deleted_at.is_(None))
        result = await self.session.execute(stmt)
        repo = result.scalars().first()
        if repo:
            await self._attach_sources([repo])
        return repo

    async def soft_delete_repository(self, repo_id: uuid.UUID) -> bool:
        repo = await self.get_repository(repo_id)
        if repo:
            repo.deleted_at = datetime.now(timezone.utc)
            await self.session.commit()
            logger.info("Repository soft deleted", repo_id=str(repo_id))
            return True
        return False

    async def get_metrics_batch(self, repo_ids: List[uuid.UUID]) -> Dict[uuid.UUID, Dict[str, Any]]:
        metrics: Dict[uuid.UUID, Dict[str, Any]] = {
            rid: {"repo_id": str(rid), "files": 0, "symbols": 0, "apis": 0, "risks": 0}
            for rid in repo_ids
        }
        if not repo_ids:
            return metrics

        ver_rows = (
            await self.session.execute(
                select(RepositoryVersion.id, RepositoryVersion.repository_id, RepositoryVersion.created_at)
                .join(Repository, RepositoryVersion.repository_id == Repository.id)
                .where(RepositoryVersion.repository_id.in_(repo_ids), Repository.deleted_at.is_(None))
                .order_by(RepositoryVersion.created_at.desc())
            )
        ).all()
        if not ver_rows:
            return metrics

        # Count metrics from each repository's latest version only to avoid double-counting re-indexes
        version_to_repo: Dict[uuid.UUID, uuid.UUID] = {}
        seen_repos: set[uuid.UUID] = set()
        for vid, rid, indexed_at in ver_rows:
            if rid is not None and rid not in seen_repos:
                seen_repos.add(rid)
                version_to_repo[vid] = rid
                # SQLite drops the UTC offset when reading timezone-aware timestamps.
                if indexed_at.tzinfo is None:
                    indexed_at = indexed_at.replace(tzinfo=timezone.utc)
                metrics[rid]["last_indexed_at"] = indexed_at.isoformat()
        version_ids = list(version_to_repo.keys())

        async def _accumulate(model: Any, field: str) -> None:
            rows = (
                await self.session.execute(
                    select(model.repository_version_id, func.count(model.id))
                    .where(model.repository_version_id.in_(version_ids))
                    .group_by(model.repository_version_id)
                )
            ).all()
            for vid, count in rows:
                rid = version_to_repo.get(vid)
                if rid is not None and rid in metrics:
                    metrics[rid][field] += int(count or 0)

        await _accumulate(FileRecord, "files")
        await _accumulate(Symbol, "symbols")
        await _accumulate(ApiEndpoint, "apis")
        await _accumulate(RiskFinding, "risks")
        return metrics

    async def get_repository_metrics(self, repo_id: uuid.UUID) -> Dict[str, Any]:
        batch = await self.get_metrics_batch([repo_id])
        return batch[repo_id]
