import msgpack
import hashlib
from functools import wraps
from typing import Any, Callable
from app.infrastructure.redis.client import get_redis_client
from app.core.telemetry import repo_cache_hits_total, repo_cache_misses_total

class CacheManager:
    def __init__(self, prefix: str = 'rg'):
        self.prefix = prefix
    
    def _make_key(self, *parts: str) -> str:
        return f'{self.prefix}:' + ':'.join(parts)
    
    async def get(self, key: str) -> Any | None:
        client = get_redis_client()
        # Redis client with decode_responses=True will return str, msgpack expects bytes
        # It's better to use a dedicated client for bytes or handle encoding
        # Since client might be text mode, let's create a bytes client or encode.
        # Actually client in our setup has decode_responses=True. We must disable it per command or use encoding.
        # Better: connect directly or just encode back if it's text.
        # Assuming the standard client handles bytes if passed as bytes but decode_responses causes issues.
        # Let's bypass decode_responses by using .execute_command directly or connection pool.
        # For simplicity, we just use the raw connection pool.
        pool = client.connection_pool
        async with aioredis.Redis(connection_pool=pool, decode_responses=False) as bin_client:
            data = await bin_client.get(key)
            if data is None:
                return None
            return msgpack.unpackb(data, raw=False)
    
    async def set(self, key: str, value: Any, ttl: int = 300) -> None:
        client = get_redis_client()
        data = msgpack.packb(value, use_bin_type=True)
        pool = client.connection_pool
        async with aioredis.Redis(connection_pool=pool, decode_responses=False) as bin_client:
            await bin_client.setex(key, ttl, data)
    
    async def delete(self, key: str) -> None:
        client = get_redis_client()
        await client.delete(key)
    
    async def invalidate_by_version(self, repository_version_id: str) -> int:
        """Scan and delete all cache keys for a repository version."""
        client = get_redis_client()
        pattern = f'{self.prefix}:*:{repository_version_id}:*'
        count = 0
        async for key in client.scan_iter(pattern, count=100):
            await client.delete(key)
            count += 1
        return count
    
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

import redis.asyncio as aioredis
cache = CacheManager()
