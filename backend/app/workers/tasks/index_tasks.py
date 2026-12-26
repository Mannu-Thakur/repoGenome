import asyncio
import uuid
import structlog
from typing import Any
from sqlalchemy import select
from app.workers.worker import celery_app
from app.workers.pipelines.index_pipeline import IndexPipeline

logger = structlog.get_logger(__name__)


async def _run_job_with_session(job_id: str) -> None:
    from app.domain.models import IndexJob, RepositoryVersion
    from app.infrastructure.postgres.session import AsyncSessionLocal

    async with AsyncSessionLocal() as session:
        repository_id = None
        version_id = None
        try:
            job_uuid = uuid.UUID(str(job_id))
            job = (await session.execute(select(IndexJob).where(IndexJob.id == job_uuid))).scalars().first()
            if job:
                repository_id = str(job.repository_id)
                version = RepositoryVersion(
                    id=uuid.uuid4(),
                    repository_id=job.repository_id,
                    commit_sha=job.commit_sha or "head",
                )
                session.add(version)
                await session.flush()
                version_id = str(version.id)
        except (ValueError, TypeError):
            pass

        neo4j_driver = None
        try:
            from app.infrastructure.neo4j.driver import get_driver
            neo4j_driver = await get_driver()
        except Exception:
            neo4j_driver = None

        pipeline = IndexPipeline()
        await pipeline.execute(
            job_id=job_id,
            repository_id=repository_id,
            repository_version_id=version_id,
            db_session=session,
            neo4j_driver=neo4j_driver,
        )


@celery_app.task(bind=True, max_retries=3)
def run_index_job(self: Any, job_id: str) -> None:
    logger.bind(job_id=job_id).info("Starting run_index_job task")
    try:
        asyncio.run(_run_job_with_session(job_id))
        logger.info("run_index_job task completed successfully")
    except Exception as exc:
        logger.exception("run_index_job task failed", exc=exc)
        self.retry(exc=exc, countdown=10)
