import time
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        client_ip = request.client.host if request.client else "127.0.0.1"
        is_rate_limited = False

        # Redis-backed sliding window rate limiter (graceful fallback if Redis unavailable)
        try:
            from app.infrastructure.redis.client import get_redis_client
            client = get_redis_client()
            key = f"ratelimit:{client_ip}"
            current = await client.incr(key)
            if current == 1:
                # Set expiry on first request in window
                await client.expire(key, 60)
            limit = getattr(settings.security, 'rate_limit_per_minute', 300)
            if current > limit:
                is_rate_limited = True
        except Exception:
            # Redis unavailable — allow request through
            pass

        if is_rate_limited:
            logger.warning("Rate limit exceeded", ip=client_ip, path=request.url.path)
            return JSONResponse(
                status_code=429,
                content={"detail": "Too many requests"},
                headers={"Retry-After": "60"}
            )

        return await call_next(request)
