import json
from app.infrastructure.redis.client import get_redis_client

class RepositoryEventPublisher:
    """Publishes real pipeline events to Redis Pub/Sub for WebSocket fan-out."""
    
    async def publish_progress(
        self,
        repository_id: str,
        job_id: str,
        event_type: str,
        data: dict,
    ) -> None:
        client = get_redis_client()
        message = json.dumps({
            "type": event_type,
            "job_id": job_id,
            "repository_id": repository_id,
            "data": data,
        })
        await client.publish(f'repo:{repository_id}', message)

publisher = RepositoryEventPublisher()
