from collections import deque
from collections.abc import Awaitable, Callable
import hmac
import hashlib
import json
from fastapi import APIRouter, Request, HTTPException
import structlog
from app.core.config import settings

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/webhooks", tags=["Webhooks"])

# Bounded in-memory delivery replay guard fallback (used when Redis is unavailable)
_SEEN_DELIVERIES: deque[str] = deque(maxlen=2048)
_SEEN_DELIVERIES_SET: set[str] = set()


async def _reserve_delivery(
    delivery_id: str | None,
) -> tuple[bool, Callable[[], Awaitable[None]] | None]:
    if not delivery_id:
        return False, None
    clean_id = delivery_id.strip()
    if not clean_id:
        return False, None
    try:
        from app.infrastructure.redis.client import get_redis_client
        client = get_redis_client()
        if client is not None:
            stored = await client.set(f"gh_delivery:{clean_id}", "1", nx=True, ex=86400)
            if not stored:
                return True, None

            async def release_redis() -> None:
                await client.delete(f"gh_delivery:{clean_id}")

            return False, release_redis
    except Exception:
        pass
    if clean_id in _SEEN_DELIVERIES_SET:
        return True, None
    if len(_SEEN_DELIVERIES) >= (_SEEN_DELIVERIES.maxlen or 2048):
        _SEEN_DELIVERIES_SET.discard(_SEEN_DELIVERIES.popleft())
    _SEEN_DELIVERIES.append(clean_id)
    _SEEN_DELIVERIES_SET.add(clean_id)

    async def release_local() -> None:
        if clean_id in _SEEN_DELIVERIES_SET:
            _SEEN_DELIVERIES_SET.remove(clean_id)
            _SEEN_DELIVERIES.remove(clean_id)

    return False, release_local


@router.post("/github")
async def github_webhook(request: Request) -> dict[str, object]:
    signature = request.headers.get("X-Hub-Signature-256")
    if not signature:
        raise HTTPException(status_code=400, detail="Missing signature")

    body = await request.body()
    secret = getattr(settings, "github_webhook_secret", None) or getattr(
        getattr(settings, "github", None), "app_webhook_secret", None
    )
    if secret:
        expected_sig = "sha256=" + hmac.new(
            secret.encode("utf-8") if isinstance(secret, str) else secret,
            body,
            hashlib.sha256,
        ).hexdigest()
        if not hmac.compare_digest(signature, expected_sig):
            raise HTTPException(status_code=401, detail="Invalid webhook signature")
    elif settings.app_env != "development":
        raise HTTPException(status_code=503, detail="GitHub webhook secret not configured")

    try:
        payload = json.loads(body.decode("utf-8")) if body else {}
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise HTTPException(status_code=400, detail="Invalid JSON payload")
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="Webhook payload must be a JSON object")

    event = (request.headers.get("X-GitHub-Event") or "unknown").strip() or "unknown"
    delivery_id = request.headers.get("X-GitHub-Delivery")
    duplicate, release = await _reserve_delivery(delivery_id)
    if duplicate:
        logger.info("Ignoring duplicate GitHub webhook delivery", delivery_id=delivery_id, github_event=event)
        return {"status": "ok", "event": event, "queued": False, "duplicate": True}

    logger.info("Received GitHub webhook", github_event=event, delivery_id=delivery_id)

    queued = False
    if event == "push":
        try:
            from app.workers.tasks.webhook_tasks import process_github_webhook
            process_github_webhook.delay(event, payload)
            queued = True
        except Exception as err:
            if release:
                try:
                    await release()
                except Exception:
                    logger.exception("Could not release webhook delivery", delivery_id=delivery_id)
            logger.warning("Webhook worker queue unavailable; event acknowledged without queuing", error=str(err))

    return {"status": "ok", "event": event, "queued": queued, "duplicate": False}
