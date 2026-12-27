import json
from typing import Any, Callable
try:
    import msgpack
except ImportError:  # pragma: no cover - fallback when msgpack is not installed
    msgpack = None  # type: ignore[assignment]
try:
    import redis.asyncio as aioredis
except ImportError:  # pragma: no cover - optional dependency in minimal envs
    aioredis = None  # type: ignore[assignment]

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
        # Reusable binary client — recreated automatically if the shared pool resets
        self._bin_client: Any = None
        self._pool: Any = None

    def _make_key(self, *parts: str) -> str:
        return f'{self.prefix}:' + ':'.join(parts)

    def _get_bin_client(self) -> Any:
        """Return a binary-mode Redis client reusing the current shared connection pool."""
        client = get_redis_client()
        if client is None or aioredis is None:
            self._bin_client = None
            self._pool = None
            return None
        pool = client.connection_pool
        if self._bin_client is None or self._pool is not pool:
            self._bin_client = aioredis.Redis(connection_pool=pool, decode_responses=False)
            self._pool = pool
        return self._bin_client

    async def get(self, key: str) -> Any | None:
        try:
            bin_client = self._get_bin_client()
            if bin_client is None:
                return None
            data = await bin_client.get(key)
            if data is None:
                return None
            if msgpack is not None:
                return msgpack.unpackb(data, raw=False)
            return json.loads(data.decode("utf-8"))
        except Exception:
            return None

    async def set(self, key: str, value: Any, ttl: int = 300) -> None:
        try:
            bin_client = self._get_bin_client()
            if bin_client is None or ttl <= 0:
                return
            if msgpack is not None:
                data = msgpack.packb(value, use_bin_type=True)
            else:
                data = json.dumps(value).encode("utf-8")
            await bin_client.setex(key, ttl, data)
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
        self, key: str, compute_fn: Callable, ttl: int = 300
    ) -> Any:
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

