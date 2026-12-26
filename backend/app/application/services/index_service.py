import asyncio
import os
import uuid
from datetime import datetime, timezone
from typing import List, Optional

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.domain.enums import JobStatus, JobTrigger, JobType
from app.domain.models import IndexJob, Repository, RepositorySource
from app.infrastructure.git.clone_manager import clone_manager
from app.infrastructure.postgres.repositories.index_job_repository import IndexJobRepository

logger = structlog.get_logger(__name__)


def serialize_index_job(job: IndexJob) -> dict:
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

    async def _resolve_repository_source(self, repository_id: uuid.UUID) -> tuple[Repository, Optional[RepositorySource]]:
        repo_stmt = select(Repository).where(
            Repository.id == repository_id,
            Repository.deleted_at.is_(None),
        )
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
        repo, source = await self._resolve_repository_source(repository_id)

        job_repo = IndexJobRepository(self.session)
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
            asyncio.create_task(
                self.run_index_job_background(job.id, repository_id, source_url, is_default_backend)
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
    ) -> None:
        from app.application.services.indexer import CodebaseIndexer
        from app.infrastructure.postgres.session import AsyncSessionLocal

        cloned_path = None
        target_dir: Optional[str] = None

        async with AsyncSessionLocal() as bg_session:
            job_repo = IndexJobRepository(bg_session)
            try:
                job = await job_repo.get(job_id)
                if not job or job.status == JobStatus.CANCELLED:
                    return

                await job_repo.transition_status(job_id, JobStatus.CLONING)
                await job_repo.update_progress(job_id, 15, "cloning", 0)
                await bg_session.commit()

                if source_url and source_url.startswith(("http://", "https://", "git://", "git@")):
                    cloned_path = await clone_manager.shallow_clone(source_url)
                    target_dir = str(cloned_path)
                elif source_url and os.path.isdir(source_url):
                    target_dir = source_url
                elif is_default_backend:
                    target_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))

                if not target_dir or not os.path.isdir(target_dir):
                    await job_repo.fail_job(
                        job_id,
                        "SOURCE_UNAVAILABLE",
                        f"Repository source is unavailable for indexing: {source_url or 'none'}",
                    )
                    await bg_session.commit()
                    return

                # Refresh check in case job was cancelled during cloning
                job = await job_repo.get(job_id)
                if job and job.status == JobStatus.CANCELLED:
                    return

                await job_repo.transition_status(job_id, JobStatus.PARSING)
                await job_repo.update_progress(job_id, 45, "parsing", 0)
                await bg_session.commit()

                indexer = CodebaseIndexer(bg_session)
                stats = await indexer.index_directory(repository_id, target_dir)

                files_count = int(stats.get("files", 0))
                symbols_count = int(stats.get("symbols", 0))
                deps_count = int(stats.get("dependencies", 0))

                await job_repo.update_progress(job_id, 90, "finalizing", files_count)
                await job_repo.complete_job(
                    job_id=job_id,
                    symbols_extracted=symbols_count,
                    nodes_created=symbols_count,
                    edges_created=deps_count,
                )
                await bg_session.commit()
                logger.info(
                    "Background index job completed",
                    job_id=str(job_id),
                    repository_id=str(repository_id),
                    files=files_count,
                    symbols=symbols_count,
                )
            except Exception as err:
                await bg_session.rollback()
                logger.error("Background index job failed", job_id=str(job_id), error=str(err))
                try:
                    await job_repo.fail_job(job_id, "INDEX_ERROR", str(err)[:950])
                    await bg_session.commit()
                except Exception:
                    pass
            finally:
                if cloned_path and os.path.exists(str(cloned_path)):
                    try:
                        clone_manager.cleanup(cloned_path)
                    except Exception:
                        pass
