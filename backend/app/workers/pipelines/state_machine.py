from typing import Any, Optional
import json
import uuid
import structlog
from app.domain.enums import JobStatus
from app.infrastructure.redis.client import get_redis_client

logger = structlog.get_logger(__name__)

_STATUS_MAP = {
    "PENDING": JobStatus.QUEUED,
    "QUEUED": JobStatus.QUEUED,
    "IN_PROGRESS": JobStatus.PARSING,
    "CLONING": JobStatus.CLONING,
    "PARSING": JobStatus.PARSING,
    "ANALYZING": JobStatus.ANALYZING,
    "BUILDING_GRAPH": JobStatus.BUILDING_GRAPH,
    "ANALYZING_RISKS": JobStatus.ANALYZING_RISKS,
    "BUILDING_INDEX": JobStatus.BUILDING_INDEX,
    "COMPLETED": JobStatus.COMPLETED,
    "FAILED": JobStatus.FAILED,
    "CANCELLED": JobStatus.CANCELLED,
}


class JobStateMachine:
    VALID_TRANSITIONS = {
        "PENDING": ["IN_PROGRESS", "CLONING", "PARSING", "FAILED", "CANCELLED"],
        "QUEUED": ["IN_PROGRESS", "CLONING", "PARSING", "FAILED", "CANCELLED"],
        "IN_PROGRESS": ["ANALYZING", "BUILDING_GRAPH", "ANALYZING_RISKS", "BUILDING_INDEX", "COMPLETED", "FAILED", "CANCELLED"],
        "CLONING": ["PARSING", "FAILED", "CANCELLED"],
        "PARSING": ["ANALYZING", "FAILED", "CANCELLED"],
        "ANALYZING": ["BUILDING_GRAPH", "FAILED", "CANCELLED"],
        "BUILDING_GRAPH": ["ANALYZING_RISKS", "FAILED", "CANCELLED"],
        "ANALYZING_RISKS": ["BUILDING_INDEX", "FAILED", "CANCELLED"],
        "BUILDING_INDEX": ["COMPLETED", "FAILED", "CANCELLED"],
        "COMPLETED": [],
        "FAILED": ["PENDING", "QUEUED"],
        "CANCELLED": ["QUEUED"],
    }

    async def transition(
        self,
        job_id: str,
        new_status: str,
        progress: int = 0,
        message: str = "",
        files_processed: int = 0,
        symbols_extracted: int = 0,
        nodes_created: int = 0,
        edges_created: int = 0,
        db_session: Optional[Any] = None,
    ) -> None:
        logger.bind(job_id=job_id).info(
            "Transitioning job state",
            new_status=new_status,
            progress=progress,
            detail=message,
        )

        # Persist state update to PostgreSQL / SQLite when job_id is a valid UUID
        try:
            job_uuid = uuid.UUID(str(job_id))
        except (ValueError, TypeError):
            job_uuid = None

        async def _apply_update(session: Any) -> None:
            from app.infrastructure.postgres.repositories.index_job_repository import IndexJobRepository

            mapped_status = _STATUS_MAP.get(str(new_status).upper(), JobStatus.PARSING)
            job_repo = IndexJobRepository(session)
            job = await job_repo.get_by_id(job_uuid)
            if job is not None:
                if mapped_status == JobStatus.COMPLETED:
                    await job_repo.complete_job(
                        job_id=job_uuid,
                        symbols_extracted=symbols_extracted or job.symbols_extracted,
                        nodes_created=nodes_created or job.graph_nodes_created,
                        edges_created=edges_created or job.graph_edges_created,
                    )
                    if files_processed:
                        await job_repo.update_progress(job_uuid, 100, "completed", files_processed)
                elif mapped_status == JobStatus.FAILED:
                    await job_repo.fail_job(job_uuid, "PIPELINE_ERROR", (message or "Pipeline failed")[:950])
                else:
                    await job_repo.update_progress(
                        job_uuid,
                        max(0, min(100, int(progress))),
                        (message or mapped_status.value)[:250],
                        files_processed or job.files_processed,
                    )
                    if job.status != mapped_status:
                        try:
                            await job_repo.transition_status(job_uuid, mapped_status)
                        except Exception:
                            pass
                await session.commit()

        if job_uuid is not None:
            try:
                if db_session is not None:
                    await _apply_update(db_session)
                else:
                    from app.infrastructure.postgres.session import AsyncSessionLocal
                    async with AsyncSessionLocal() as session:
                        await _apply_update(session)
            except Exception as err:
                logger.warning("Failed persisting job state transition to DB", job_id=job_id, error=str(err))

        # Publish real-time progress to Redis pub/sub when available
        try:
            client = get_redis_client()
            if client:
                await client.publish(
                    f"job_updates:{job_id}",
                    json.dumps(
                        {
                            "job_id": str(job_id),
                            "status": new_status,
                            "progress": progress,
                            "message": message,
                        }
                    ),
                )
        except Exception as err:
            logger.warning("Failed to publish job state transition to Redis", error=str(err))
