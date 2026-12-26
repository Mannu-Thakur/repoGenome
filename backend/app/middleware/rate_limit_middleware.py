from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

_EXEMPT_PREFIXES = ("/health", "/api/v1/health", "/metrics")
_PERIOD_SECONDS = {"second": 1, "minute": 60, "hour": 3600, "day": 86400}


def parse_rate_limit(spec: str | None, default_limit: int = 200, default_window: int = 60) -> tuple[int, int]:
    """Parse specs like '200/minute' into (max_requests, window_seconds)."""
    if not spec or "/" not in spec:
        return default_limit, default_window
    raw_count, raw_period = spec.split("/", 1)
    try:
        limit = max(1, int(raw_count.strip()))
    except ValueError:
        return default_limit, default_window
    window = _PERIOD_SECONDS.get(raw_period.strip().lower(), default_window)
    return limit, window


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        if any(path == prefix or path.startswith(f"{prefix}/") for prefix in _EXEMPT_PREFIXES):
            return await call_next(request)

        client_ip = request.client.host if request.client else "127.0.0.1"
        limit, window_seconds = parse_rate_limit(getattr(settings.rate_limits, "api", None))
        is_rate_limited = False
        remaining: int | None = None

        # Redis-backed fixed window rate limiter (graceful fallback if Redis unavailable)
        try:
            from app.infrastructure.redis.client import get_redis_client
            client = get_redis_client()
            if client is not None:
                key = f"ratelimit:{client_ip}"
                current = await client.incr(key)
                if current == 1:
                    await client.expire(key, window_seconds)
                else:
                    ttl = await client.ttl(key)
                    if ttl == -1:
                        await client.expire(key, window_seconds)
                remaining = max(0, limit - int(current))
                if int(current) > limit:
                    is_rate_limited = True
        except Exception:
            # Redis unavailable — allow request through
            pass

        if is_rate_limited:
            logger.warning("Rate limit exceeded", ip=client_ip, path=path)
            return JSONResponse(
                status_code=429,
                content={"detail": "Too many requests"},
                headers={
                    "Retry-After": str(window_seconds),
                    "X-RateLimit-Limit": str(limit),
                    "X-RateLimit-Remaining": "0",
                },
            )

        response = await call_next(request)
        if remaining is not None:
            response.headers["X-RateLimit-Limit"] = str(limit)
            response.headers["X-RateLimit-Remaining"] = str(remaining)
        return response
