import asyncio
import uuid
import structlog
from typing import Any
from app.application.services.pipeline_runner import staged_version
from app.workers.worker import TaskContext, worker_task
from app.workers.pipelines.index_pipeline import IndexPipeline

logger = structlog.get_logger(__name__)


async def _run_job_with_session(job_id: str) -> None:
    from app.domain.models import IndexJob
    from app.infrastructure.neo4j.driver import close_driver, get_driver
    from app.infrastructure.postgres.session import AsyncSessionLocal, dispose_engine

    neo4j_driver = None
    try:
        async with AsyncSessionLocal() as session:
            from app.domain.enums import JobStatus

            job = await session.get(IndexJob, uuid.UUID(job_id))
            if not job or job.status in {JobStatus.COMPLETED, JobStatus.CANCELLED, JobStatus.FAILED}:
                return
            repository_id = str(job.repository_id)

            try:
                neo4j_driver = await get_driver()
            except Exception:
                neo4j_driver = None

            async with staged_version(session, job.commit_sha) as version_id:
                pipeline = IndexPipeline()
                await pipeline.execute(
                    job_id=job_id,
                    repository_id=repository_id,
                    repository_version_id=str(version_id),
                    db_session=session,
                    neo4j_driver=neo4j_driver,
                )
    finally:
        if neo4j_driver is not None:
            try:
                await close_driver()
            except Exception:
                pass
        try:
            await dispose_engine()
        except Exception:
            pass


async def _mark_job_failed(job_id: str, error_message: str) -> None:
    from app.infrastructure.postgres.session import AsyncSessionLocal, dispose_engine
    from app.workers.pipelines.state_machine import JobStateMachine

    try:
        async with AsyncSessionLocal() as session:
            await JobStateMachine().transition(
                job_id,
                "FAILED",
                progress=0,
                message=error_message[:950],
                db_session=session,
            )
    finally:
        try:
            await dispose_engine()
        except Exception:
            pass


@worker_task
def run_index_job(self: TaskContext, job_id: str) -> None:
    logger.bind(job_id=job_id).info("Starting run_index_job task")
    try:
        asyncio.run(_run_job_with_session(job_id))
        logger.info("run_index_job task completed successfully")
    except Exception as exc:
        logger.exception("run_index_job task failed", exc=exc)
        if getattr(self.request, "retries", 0) >= self.max_retries:
            try:
                asyncio.run(_mark_job_failed(job_id, f"Index task failed after retries: {exc}"))
            except Exception:
                pass
            raise
        self.retry(exc=exc, countdown=10)
