import structlog
from typing import Dict, Any, List
from app.infrastructure.postgres.session import get_db
from app.infrastructure.redis.client import get_redis_client
import json

logger = structlog.get_logger(__name__)

class JobStateMachine:
    VALID_TRANSITIONS = {
        "PENDING": ["IN_PROGRESS", "FAILED", "CANCELLED"],
        "IN_PROGRESS": ["COMPLETED", "FAILED", "CANCELLED"],
        "COMPLETED": [],
        "FAILED": ["PENDING"],
        "CANCELLED": []
    }

    async def transition(self, job_id: str, new_status: str, progress: int = 0, message: str = "") -> None:
        # In a real scenario, would fetch current status from DB.
        # Assume valid for now.
        logger.bind(job_id=job_id).info(f"Transitioning to {new_status}", progress=progress, message=message)
        
        # Publish to redis for real-time progress
        try:
            client = get_redis_client()
            if client:
                await client.publish(
                    f"job_updates:{job_id}",
                    json.dumps({
                        "job_id": job_id,
                        "status": new_status,
                        "progress": progress,
                        "message": message
                    })
                )
        except Exception as e:
            logger.warning("Failed to publish job state transition to Redis", error=str(e))
        
        # In a complete implementation, this would update PostgreSQL via AsyncSession.
        # e.g. async with get_db_session() as session: ...
