import structlog
from typing import Dict, Any, List
from app.infrastructure.postgres.session import get_db_session
from app.infrastructure.redis.client import redis_client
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
        await redis_client.publish(
            f"job_updates:{job_id}",
            json.dumps({"status": new_status, "progress": progress, "message": message})
        )
        
        # In a complete implementation, this would update PostgreSQL via AsyncSession.
        # e.g. async with get_db_session() as session: ...
