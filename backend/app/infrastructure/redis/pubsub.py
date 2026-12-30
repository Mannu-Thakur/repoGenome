import asyncio
import json
from collections.abc import AsyncIterator, Mapping
import structlog
from app.infrastructure.redis.client import get_redis_client

logger = structlog.get_logger(__name__)


class RepositoryEventPublisher:
    """Publishes and subscribes to real pipeline events over Redis Pub/Sub."""

    async def publish_progress(
        self,
        repository_id: str,
        job_id: str,
        event_type: str,
        data: Mapping[str, object],
    ) -> None:
        client = get_redis_client()
        if client is None:
            return
        payload = {
            "type": event_type,
            "job_id": job_id,
            "repository_id": repository_id,
            **data,
        }
        await client.publish(f"repo:{repository_id}", json.dumps(payload))

    async def subscribe_channel(
        self,
        channel: str,
        connect_timeout: float = 0.5,
    ) -> AsyncIterator[dict[str, object]]:
        """Yield decoded JSON events from a Redis Pub/Sub channel until cancelled."""
        client = get_redis_client()
        if client is None:
            return
        pubsub = client.pubsub()
        try:
            await asyncio.wait_for(pubsub.subscribe(channel), timeout=connect_timeout)
            while True:
                msg = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
                if msg and msg.get("data"):
                    raw = msg["data"]
                    if isinstance(raw, bytes):
                        raw = raw.decode("utf-8", errors="replace")
                    if isinstance(raw, str):
                        try:
                            parsed = json.loads(raw)
                            if isinstance(parsed, dict):
                                yield parsed
                        except json.JSONDecodeError:
                            logger.debug("Ignoring malformed pubsub JSON payload", channel=channel)
                else:
                    await asyncio.sleep(0.1)
        except asyncio.CancelledError:
            raise
        except Exception as err:
            logger.debug("Redis pubsub subscription unavailable", channel=channel, error=str(err))
        finally:
            try:
                await pubsub.unsubscribe(channel)
            except Exception:
                pass
            try:
                await pubsub.close()
            except Exception:
                pass


publisher = RepositoryEventPublisher()
