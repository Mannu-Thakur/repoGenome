import asyncio
import structlog
from typing import Any
from app.workers.worker import celery_app
from app.workers.pipelines.stages.embedding import EmbeddingStage
from app.workers.pipelines.stages.base_stage import PipelineContext

logger = structlog.get_logger(__name__)

@celery_app.task(bind=True, max_retries=3)
def generate_embeddings_task(self: Any, repository_version_id: str) -> None:
    logger.bind(repository_version_id=repository_version_id).info("Starting generate_embeddings_task")
    try:
        stage = EmbeddingStage()
        context = PipelineContext(job_id="embedding_job", repository_version_id=repository_version_id)
        asyncio.run(stage.execute(context))
        logger.info("generate_embeddings_task completed successfully")
    except Exception as exc:
        logger.exception("generate_embeddings_task failed", exc=exc)
        self.retry(exc=exc, countdown=10)
