import hmac
import hashlib
from app.core.config import settings
from app.core.exceptions import AuthenticationError

def verify_github_webhook_signature(payload: bytes, signature_header: str | None) -> None:
    """Verify X-Hub-Signature-256 header. Raises AuthenticationError if invalid."""
    if not signature_header:
        raise AuthenticationError('Missing X-Hub-Signature-256 header')
    if not signature_header.startswith('sha256='):
        raise AuthenticationError('Invalid signature format')
    
    secret = settings.github.app_webhook_secret
    if not secret:
        raise AuthenticationError('Webhook secret not configured')
    
    computed = hmac.new(
        secret.encode(),
        payload,
        hashlib.sha256
    ).hexdigest()
    expected = signature_header.removeprefix('sha256=')
    
    if not hmac.compare_digest(computed, expected):
        raise AuthenticationError('Webhook signature verification failed')
