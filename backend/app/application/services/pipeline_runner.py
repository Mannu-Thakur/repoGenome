import asyncio
import os
import shutil
import uuid
from pathlib import Path
from typing import Optional

import structlog

from app.domain.enums import JobStatus
from app.domain.models import RepositoryVersion
from app.infrastructure.postgres.repositories.index_job_repository import IndexJobRepository
from app.workers.pipelines.index_pipeline import IndexPipeline

logger = structlog.get_logger(__name__)


async def _try_get_neo4j_driver() -> Optional[object]:
    try:
        from app.infrastructure.neo4j.driver import get_driver

        return await asyncio.wait_for(get_driver(), timeout=1.5)
    except Exception:
        return None


async def run_index_pipeline_for_job(
    job_id: uuid.UUID,
    repository_id: uuid.UUID,
    *,
    workspace_path: Optional[str] = None,
    source_url: Optional[str] = None,
    branch: Optional[str] = None,
    cleanup_dir: Optional[Path] = None,
    session_factory: Optional[object] = None,
) -> Optional[uuid.UUID]:
    """Execute the 16-stage IndexPipeline for an IndexJob using a fresh RepositoryVersion."""
    from app.infrastructure.postgres.session import AsyncSessionLocal

    factory = session_factory or AsyncSessionLocal
    resolved_workspace = workspace_path if (workspace_path and os.path.isdir(workspace_path)) else None
    if resolved_workspace is None and source_url and os.path.isdir(source_url):
        resolved_workspace = source_url

    version_id: Optional[uuid.UUID] = None
    try:
        async with factory() as bg_session:  # type: ignore[operator]
            job_repo = IndexJobRepository(bg_session)
            job = await job_repo.get(job_id)
            if not job or job.status == JobStatus.CANCELLED:
                return None

            version = RepositoryVersion(
                id=uuid.uuid4(),
                repository_id=repository_id,
                commit_sha=(branch or job.commit_sha or "head").strip()[:64] or "head",
            )
            bg_session.add(version)
            await bg_session.flush()
            version_id = version.id

            neo4j_driver = await _try_get_neo4j_driver()
            pipeline = IndexPipeline()
            await pipeline.execute(
                job_id=str(job_id),
                workspace_path=resolved_workspace,
                repository_id=str(repository_id),
                repository_version_id=str(version.id),
                db_session=bg_session,
                neo4j_driver=neo4j_driver,
                source_url=source_url,
                branch=branch,
            )
            return version_id
    except Exception as exc:
        logger.error(
            "Pipeline indexing job failed",
            job_id=str(job_id),
            repository_id=str(repository_id),
            error=str(exc),
        )
        try:
            async with factory() as err_session:  # type: ignore[operator]
                job_repo = IndexJobRepository(err_session)
                await job_repo.fail_job(job_id, "INDEX_ERROR", str(exc)[:950])
                await err_session.commit()
        except Exception:
            pass
        return None
    finally:
        if cleanup_dir and cleanup_dir.exists():
            shutil.rmtree(cleanup_dir, ignore_errors=True)
