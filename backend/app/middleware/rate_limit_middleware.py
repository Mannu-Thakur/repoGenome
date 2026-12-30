from starlette.responses import Response
import re
import time
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

_EXEMPT_PREFIXES = ("/health", "/api/v1/health", "/metrics")
_PERIOD_SECONDS = {"second": 1, "minute": 60, "hour": 3600, "day": 86400}
_LOGIN_PATHS = {"/api/v1/auth/login", "/api/v1/auth/register"}
_INDEX_PATH_RE = re.compile(r"^/api/v1/repositories/[^/]+/indexes/?$")
_AI_QUERY_PATH_RE = re.compile(
    r"^/api/v1/(?:repositories/[^/]+/query|chat/sessions/[^/]+/messages)/?$"
)

# Bounded in-memory fallback buckets: key -> (count, window_expiry_monotonic)
_MEM_BUCKETS: dict[str, tuple[int, float]] = {}
_MAX_MEM_BUCKETS = 10000


def reset_rate_limits() -> None:
    """Clear in-memory fallback rate-limit buckets (useful in tests)."""
    _MEM_BUCKETS.clear()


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


def resolve_rate_limit(path: str, method: str) -> tuple[str, int, int]:
    """Return (bucket_name, max_requests, window_seconds) for a request route."""
    rl = settings.rate_limits
    upper_method = method.upper()
    if upper_method == "POST":
        if path.rstrip("/") in _LOGIN_PATHS:
            limit, window = parse_rate_limit(getattr(rl, "login", None), default_limit=10, default_window=60)
            return "login", limit, window
        if _INDEX_PATH_RE.match(path):
            limit, window = parse_rate_limit(getattr(rl, "index", None), default_limit=5, default_window=3600)
            return "index", limit, window
        if _AI_QUERY_PATH_RE.match(path):
            limit, window = parse_rate_limit(getattr(rl, "ai_query", None), default_limit=30, default_window=3600)
            return "ai_query", limit, window
    limit, window = parse_rate_limit(getattr(rl, "api", None), default_limit=200, default_window=60)
    return "api", limit, window


def _check_memory_bucket(key: str, limit: int, window_seconds: int) -> tuple[bool, int]:
    now = time.monotonic()
    if len(_MEM_BUCKETS) >= _MAX_MEM_BUCKETS:
        expired = [k for k, (_, exp) in _MEM_BUCKETS.items() if exp <= now]
        for k in expired:
            _MEM_BUCKETS.pop(k, None)
        if len(_MEM_BUCKETS) >= _MAX_MEM_BUCKETS:
            for k in list(_MEM_BUCKETS.keys())[: _MAX_MEM_BUCKETS // 10]:
                _MEM_BUCKETS.pop(k, None)

    count, expiry = _MEM_BUCKETS.get(key, (0, now + window_seconds))
    if expiry <= now:
        count = 0
        expiry = now + window_seconds
    count += 1
    _MEM_BUCKETS[key] = (count, expiry)
    remaining = max(0, limit - count)
    return count > limit, remaining


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        path = request.url.path
        if any(path == prefix or path.startswith(f"{prefix}/") for prefix in _EXEMPT_PREFIXES):
            return await call_next(request)

        client_ip = request.client.host if request.client else "127.0.0.1"
        bucket, limit, window_seconds = resolve_rate_limit(path, request.method)
        key = f"ratelimit:{bucket}:{client_ip}"
        is_rate_limited = False
        remaining: int | None = None
        used_redis = False

        # Redis-backed fixed window rate limiter with bounded in-memory fallback
        try:
            from app.infrastructure.redis.client import get_redis_client
            client = get_redis_client()
            if client is not None:
                current = await client.incr(key)
                if current == 1:
                    await client.expire(key, window_seconds)
                else:
                    ttl = await client.ttl(key)
                    if ttl == -1:
                        await client.expire(key, window_seconds)
                remaining = max(0, limit - int(current))
                is_rate_limited = int(current) > limit
                used_redis = True
        except Exception:
            used_redis = False

        if not used_redis:
            is_rate_limited, remaining = _check_memory_bucket(key, limit, window_seconds)

        if is_rate_limited:
            logger.warning("Rate limit exceeded", ip=client_ip, path=path, bucket=bucket)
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
