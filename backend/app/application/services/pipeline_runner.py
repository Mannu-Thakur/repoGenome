import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
import os
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import structlog
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.enums import JobStatus
from app.domain.models import RepositoryVersion
from app.infrastructure.postgres.repositories.index_job_repository import IndexJobRepository
from app.workers.pipelines.index_pipeline import IndexPipeline

logger = structlog.get_logger(__name__)


@asynccontextmanager
async def staged_version(session: AsyncSession, commit_sha: str | None) -> AsyncIterator[uuid.UUID]:
    """Keep partial runs out of the repository until the completion transaction."""
    version_id = uuid.uuid4()
    session.add(RepositoryVersion(
        id=version_id,
        repository_id=None,
        created_at=datetime.now(timezone.utc),
        commit_sha=(commit_sha or "head").strip()[:40] or "head",
    ))
    await session.flush()
    try:
        yield version_id
    finally:
        # A stage may have committed progress and left an unpublished version behind.
        await session.rollback()
        removed = await session.execute(
            delete(RepositoryVersion).where(
                RepositoryVersion.id == version_id, RepositoryVersion.repository_id.is_(None)
            )
        )
        if removed.rowcount and session.get_bind().dialect.name == "sqlite":
            # SQLite connections may have foreign-key cascades disabled.
            from app.domain.models import (
                ApiEndpoint, DatabaseEntity, Dependency, EmbeddingReference, EventChannel,
                FileRecord, RiskFinding, Symbol,
            )

            for model in (EmbeddingReference, RiskFinding, EventChannel, DatabaseEntity,
                          ApiEndpoint, Dependency, Symbol, FileRecord):
                await session.execute(delete(model).where(model.repository_version_id == version_id))
        await session.commit()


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
            if not job or job.repository_id != repository_id or job.status != JobStatus.QUEUED:
                return None

            async with staged_version(bg_session, job.commit_sha) as version_id:
                neo4j_driver = await _try_get_neo4j_driver()
                pipeline = IndexPipeline()
                await pipeline.execute(
                    job_id=str(job_id),
                    workspace_path=resolved_workspace,
                    repository_id=str(repository_id),
                    repository_version_id=str(version_id),
                    db_session=bg_session,
                    neo4j_driver=neo4j_driver,
                    source_url=source_url,
                    branch=branch,
                )
            published = await bg_session.get(RepositoryVersion, version_id)
            return version_id if published and published.repository_id == repository_id else None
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
