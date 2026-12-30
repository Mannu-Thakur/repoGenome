from typing import Any
try:
    import redis.asyncio as redis_async
except ImportError:
    aioredis = None
else:
    aioredis = redis_async

from app.core.config import settings

_pool: Any = None

def get_redis_pool() -> Any:
    global _pool
    if aioredis is None or not settings.redis.url or not settings.redis.url.strip():
        return None
    if _pool is None:
        _pool = aioredis.ConnectionPool.from_url(
            settings.redis.url,
            max_connections=settings.redis.max_connections,
            socket_timeout=settings.redis.socket_timeout,
            socket_connect_timeout=settings.redis.socket_connect_timeout,
            retry_on_timeout=settings.redis.retry_on_timeout,
            decode_responses=True,
        )
    return _pool

def get_redis_client() -> Any:
    pool = get_redis_pool()
    if pool is None or aioredis is None:
        return None
    return aioredis.Redis(connection_pool=pool)

async def close_redis_pool() -> None:
    global _pool
    if _pool is not None:
        await _pool.disconnect()
        _pool = None

async def check_redis_health() -> tuple[bool, float]:
    import time
    start = time.monotonic()
    try:
        client = get_redis_client()
        if not client:
            return False, -1.0
        await client.ping()
        return True, (time.monotonic() - start) * 1000
    except Exception:
        return False, -1.0
