import asyncio
import structlog
from typing import Any, Dict
from app.workers.worker import celery_app
from app.workers.pipelines.incremental import IncrementalPipeline

logger = structlog.get_logger(__name__)

@celery_app.task(bind=True, max_retries=3)
def process_github_webhook(self: Any, event_type: str, payload: Dict[str, Any]) -> None:
    logger.bind(event_type=event_type).info("Starting process_github_webhook task")
    if event_type != "push":
        logger.info("Skipping non-push webhook event")
        return
    
    try:
        pipeline = IncrementalPipeline()
        asyncio.run(pipeline.execute(payload))
        logger.info("process_github_webhook task completed successfully")
    except Exception as exc:
        logger.exception("process_github_webhook task failed", exc=exc)
        self.retry(exc=exc, countdown=10)
