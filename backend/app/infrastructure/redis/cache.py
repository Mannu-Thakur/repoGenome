import json
from typing import Any, Awaitable, Callable

from app.infrastructure.redis.client import get_redis_client
from app.core.telemetry import repo_cache_hits_total, repo_cache_misses_total


def _escape_redis_glob(value: str) -> str:
    return (
        str(value)
        .replace("\\", "\\\\")
        .replace("*", "\\*")
        .replace("?", "\\?")
        .replace("[", "\\[")
        .replace("]", "\\]")
    )


class CacheManager:
    def __init__(self, prefix: str = 'rg'):
        self.prefix = prefix

    def _make_key(self, *parts: str) -> str:
        return f'{self.prefix}:' + ':'.join(parts)

    async def get(self, key: str) -> object | None:
        try:
            client = get_redis_client()
            if client is None:
                return None
            data = await client.get(key)
            return json.loads(data) if data is not None else None
        except Exception:
            # An unavailable cache or an older binary entry is a cache miss.
            return None

    async def set(self, key: str, value: object, ttl: int = 300) -> None:
        try:
            client = get_redis_client()
            if client is not None and ttl > 0:
                # The shared pool decodes responses as text, including cache reads.
                await client.setex(key, ttl, json.dumps(value, ensure_ascii=False))
        except Exception:
            pass

    async def delete(self, key: str) -> None:
        try:
            client = get_redis_client()
            if client is None:
                return
            await client.delete(key)
        except Exception:
            pass

    async def invalidate_by_version(self, repository_version_id: str) -> int:
        """Scan and delete all cache keys for a repository version."""
        if not repository_version_id:
            return 0
        try:
            client = get_redis_client()
            if client is None:
                return 0
            escaped_id = _escape_redis_glob(repository_version_id)
            pattern = f'{self.prefix}:*:{escaped_id}:*'
            count = 0
            async for key in client.scan_iter(pattern, count=100):
                await client.delete(key)
                count += 1
            return count
        except Exception:
            return 0

    async def get_or_compute(
        self, key: str, compute_fn: Callable[[], Awaitable[Any]], ttl: int = 300
    ) -> object:
        prefix = key.split(':')[1] if ':' in key else 'unknown'
        value = await self.get(key)
        if value is not None:
            repo_cache_hits_total.labels(key_prefix=prefix).inc()
            return value
        repo_cache_misses_total.labels(key_prefix=prefix).inc()
        value = await compute_fn()
        await self.set(key, value, ttl)
        return value


cache = CacheManager()

