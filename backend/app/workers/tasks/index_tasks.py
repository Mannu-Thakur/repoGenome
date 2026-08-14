import asyncio
import structlog
from typing import Any
from app.workers.worker import celery_app
from app.workers.pipelines.index_pipeline import IndexPipeline

logger = structlog.get_logger(__name__)

@celery_app.task(bind=True, max_retries=3)
def run_index_job(self: Any, job_id: str) -> None:
    logger.bind(job_id=job_id).info("Starting run_index_job task")
    try:
        pipeline = IndexPipeline()
        asyncio.run(pipeline.execute(job_id))
        logger.info("run_index_job task completed successfully")
    except Exception as exc:
        logger.exception("run_index_job task failed", exc=exc)
        self.retry(exc=exc, countdown=10)
