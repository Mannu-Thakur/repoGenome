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

    # Fixed: previously only checked presence of header, never validated the HMAC hash.
    # Now computes expected HMAC-SHA256 using the configured webhook secret and performs
    # constant-time comparison to prevent timing attacks.
    body = await request.body()
    secret = getattr(settings, 'github_webhook_secret', None) or getattr(
        getattr(settings, 'github', None), 'app_webhook_secret', None
    )
    if secret:
        expected_sig = "sha256=" + hmac.new(
            secret.encode("utf-8") if isinstance(secret, str) else secret,
            body,
            hashlib.sha256
        ).hexdigest()
        if not hmac.compare_digest(signature, expected_sig):
            raise HTTPException(status_code=401, detail="Invalid webhook signature")

    event = request.headers.get("X-GitHub-Event")
    logger.info("Received GitHub webhook", event=event)
    
    # Process push events
    if event == "push":
        logger.info("Processing push event")
        
    return {"status": "ok"}

