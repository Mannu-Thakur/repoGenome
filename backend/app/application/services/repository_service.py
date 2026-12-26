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
    Symbol,
    FileRecord,
    RiskFinding,
    ApiEndpoint,
    RepositoryVersion,
)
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

        _spawn_background_task(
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
        project_id: Optional[uuid.UUID] = None,
    ) -> Repository:
        archive_extractor.extract_zip(archive_path, extracted_dir)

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
            commit_sha=branch or "upload",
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
            if allowed_org_ids:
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
        return result.scalars().first()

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
                select(RepositoryVersion.id, RepositoryVersion.repository_id)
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
        for vid, rid in ver_rows:
            if rid is not None and rid not in seen_repos:
                seen_repos.add(rid)
                version_to_repo[vid] = rid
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
