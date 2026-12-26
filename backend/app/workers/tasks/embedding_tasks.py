import asyncio
import uuid
import structlog
from typing import Any
from sqlalchemy import select
from app.workers.worker import celery_app
from app.workers.pipelines.stages.embedding import EmbeddingStage
from app.workers.pipelines.stages.base_stage import PipelineContext

logger = structlog.get_logger(__name__)


async def _generate_embeddings(repository_version_id: str) -> None:
    from app.domain.models import FileRecord, Symbol
    from app.infrastructure.postgres.session import AsyncSessionLocal, dispose_engine

    version_uuid = uuid.UUID(str(repository_version_id))
    try:
        async with AsyncSessionLocal() as session:
            files = list(
                (
                    await session.execute(
                        select(FileRecord).where(FileRecord.repository_version_id == version_uuid)
                    )
                )
                .scalars()
                .all()
            )
            file_map = {f.id: f.path for f in files}
            symbols = list(
                (
                    await session.execute(
                        select(Symbol).where(Symbol.repository_version_id == version_uuid)
                    )
                )
                .scalars()
                .all()
            )

            context = PipelineContext(
                job_id=f"embedding:{repository_version_id}",
                repository_version_id=repository_version_id,
                data={
                    "db_session": session,
                    "symbols": [
                        {
                            "id": s.id,
                            "name": s.name,
                            "qualified_name": s.qualified_name,
                            "symbol_type": s.symbol_type,
                            "file_path": file_map.get(s.file_id, ""),
                            "language": s.language,
                            "start_line": s.start_line,
                            "end_line": s.end_line,
                        }
                        for s in symbols
                    ],
                    "file_sources": {},
                },
            )
            await EmbeddingStage().execute(context)
            await session.commit()
    finally:
        try:
            await dispose_engine()
        except Exception:
            pass


@celery_app.task(bind=True, max_retries=3)
def generate_embeddings_task(self: Any, repository_version_id: str) -> None:
    logger.bind(repository_version_id=repository_version_id).info("Starting generate_embeddings_task")
    try:
        asyncio.run(_generate_embeddings(repository_version_id))
        logger.info("generate_embeddings_task completed successfully")
    except Exception as exc:
        logger.exception("generate_embeddings_task failed", exc=exc)
        self.retry(exc=exc, countdown=10)
