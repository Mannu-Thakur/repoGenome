import os
import uuid
from datetime import datetime, timezone
from typing import List, Optional

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.services.pipeline_runner import run_index_pipeline_for_job
from app.application.services.repository_service import _spawn_background_task
from app.core.exceptions import JobAlreadyRunningError, NotFoundError, RepoGenomeError
from app.domain.enums import JobTrigger, JobType, SourceType
from app.domain.models import IndexJob, Repository, RepositoryBranch, RepositorySource
from app.infrastructure.postgres.repositories.index_job_repository import IndexJobRepository

logger = structlog.get_logger(__name__)


def serialize_index_job(job: IndexJob) -> dict[str, object]:
    return {
        "job_id": str(job.id),
        "id": str(job.id),
        "repository_id": str(job.repository_id),
        "job_type": job.job_type.value if hasattr(job.job_type, "value") else str(job.job_type),
        "status": job.status.value if hasattr(job.status, "value") else str(job.status),
        "trigger": job.trigger.value if hasattr(job.trigger, "value") else str(job.trigger),
        "commit_sha": job.commit_sha,
        "progress": job.progress,
        "current_stage": job.current_stage,
        "files_total": job.files_total,
        "files_processed": job.files_processed,
        "symbols_extracted": job.symbols_extracted,
        "graph_nodes_created": job.graph_nodes_created,
        "graph_edges_created": job.graph_edges_created,
        "error_code": job.error_code,
        "error_message": job.error_message,
        "created_at": job.created_at.isoformat() if job.created_at else None,
        "started_at": job.started_at.isoformat() if job.started_at else None,
        "completed_at": job.completed_at.isoformat() if job.completed_at else None,
    }


class IndexService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def _resolve_repository_source(self, repository_id: uuid.UUID, *, lock: bool = False) -> tuple[Repository, Optional[RepositorySource]]:
        repo_stmt = select(Repository).where(
            Repository.id == repository_id,
            Repository.deleted_at.is_(None),
        )
        if lock:
            repo_stmt = repo_stmt.with_for_update()
        repo = (await self.session.execute(repo_stmt)).scalars().first()
        if not repo:
            raise NotFoundError(f"Repository '{repository_id}' not found")

        src_stmt = (
            select(RepositorySource)
            .where(RepositorySource.repository_id == repository_id)
            .order_by(RepositorySource.created_at.desc())
        )
        source = (await self.session.execute(src_stmt)).scalars().first()
        return repo, source

    async def submit_index_job(
        self,
        repository_id: uuid.UUID,
        job_type: JobType = JobType.FULL,
        trigger: JobTrigger = JobTrigger.MANUAL,
        commit_sha: str = "head",
        run_async: bool = True,
    ) -> IndexJob:
        repo, source = await self._resolve_repository_source(repository_id, lock=True)

        if source and source.source_type == SourceType.ARCHIVE:
            raise RepoGenomeError(
                "ZIP contents are temporary. Upload the archive again to index it.",
                code="ARCHIVE_REUPLOAD_REQUIRED",
                status_code=409,
            )
        branch = None
        if source:
            branch = await self.session.scalar(
                select(RepositoryBranch.name).where(
                    RepositoryBranch.source_id == source.id,
                    RepositoryBranch.is_default.is_(True),
                )
            )
        job_repo = IndexJobRepository(self.session)
        if await job_repo.get_active_job(repository_id):
            raise JobAlreadyRunningError()
        job = await job_repo.create_job(
            repository_id=repository_id,
            job_type=job_type,
            trigger=trigger,
            commit_sha=commit_sha,
        )
        await self.session.commit()
        await self.session.refresh(job)

        source_url = source.source_url if source else None
        is_default_backend = repo.name == "repoGenome/backend" and not source_url

        if run_async:
            _spawn_background_task(
                self.run_index_job_background(job.id, repository_id, source_url, is_default_backend, branch)
            )

        logger.info("Index job submitted", job_id=str(job.id), repository_id=str(repository_id))
        return job

    async def list_indexes(self, repository_id: uuid.UUID, limit: int = 50) -> List[IndexJob]:
        await self._resolve_repository_source(repository_id)
        job_repo = IndexJobRepository(self.session)
        return await job_repo.get_jobs_by_repository(repository_id, limit=min(max(limit, 1), 100), cursor=None)

    @staticmethod
    async def run_index_job_background(
        job_id: uuid.UUID,
        repository_id: uuid.UUID,
        source_url: Optional[str],
        is_default_backend: bool = False,
        branch: Optional[str] = None,
    ) -> None:
        workspace_path: Optional[str] = None
        if source_url and os.path.isdir(source_url):
            workspace_path = source_url
        elif is_default_backend:
            candidate = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
            if os.path.isdir(candidate):
                workspace_path = candidate

        await run_index_pipeline_for_job(
            job_id=job_id,
            repository_id=repository_id,
            workspace_path=workspace_path,
            branch=branch,
            source_url=source_url if not workspace_path else None,
        )
