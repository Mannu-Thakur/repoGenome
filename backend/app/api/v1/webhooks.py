import hmac
import hashlib
from typing import Dict, Any
from fastapi import APIRouter, Request, HTTPException
import structlog
from app.core.config import settings

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/webhooks", tags=["Webhooks"])


@router.post("/github")
async def github_webhook(request: Request, payload: Dict[str, Any]):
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
    elif settings.app_env == "production":
        raise HTTPException(status_code=503, detail="GitHub webhook secret not configured")

    event = request.headers.get("X-GitHub-Event") or "unknown"
    logger.info("Received GitHub webhook", github_event=event)

    queued = False
    if event == "push":
        try:
            from app.workers.tasks.webhook_tasks import process_github_webhook
            process_github_webhook.delay(event, payload)
            queued = True
        except Exception as err:
            logger.warning("Webhook worker queue unavailable; event acknowledged without queuing", error=str(err))

    return {"status": "ok", "event": event, "queued": queued}
