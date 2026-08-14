import msgpack
import hashlib
import redis.asyncio as aioredis  # Fixed: moved import to top of file
from functools import wraps
from typing import Any, Callable
from app.infrastructure.redis.client import get_redis_client
from app.core.telemetry import repo_cache_hits_total, repo_cache_misses_total

class CacheManager:
    def __init__(self, prefix: str = 'rg'):
        self.prefix = prefix
        # Reusable binary client — created lazily and reused to avoid per-call pool lifecycle leaks
        self._bin_client: aioredis.Redis | None = None
    
    def _make_key(self, *parts: str) -> str:
        return f'{self.prefix}:' + ':'.join(parts)
    
    def _get_bin_client(self) -> aioredis.Redis:
        """Return a binary-mode Redis client reusing the shared connection pool."""
        if self._bin_client is None:
            client = get_redis_client()
            pool = client.connection_pool
            self._bin_client = aioredis.Redis(connection_pool=pool, decode_responses=False)
        return self._bin_client
    
    async def get(self, key: str) -> Any | None:
        try:
            bin_client = self._get_bin_client()
            data = await bin_client.get(key)
            if data is None:
                return None
            return msgpack.unpackb(data, raw=False)
        except Exception:
            return None
    
    async def set(self, key: str, value: Any, ttl: int = 300) -> None:
        try:
            bin_client = self._get_bin_client()
            data = msgpack.packb(value, use_bin_type=True)
            await bin_client.setex(key, ttl, data)
        except Exception:
            pass
    
    async def delete(self, key: str) -> None:
        try:
            client = get_redis_client()
            await client.delete(key)
        except Exception:
            pass
    
    async def invalidate_by_version(self, repository_version_id: str) -> int:
        """Scan and delete all cache keys for a repository version."""
        try:
            client = get_redis_client()
            pattern = f'{self.prefix}:*:{repository_version_id}:*'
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

