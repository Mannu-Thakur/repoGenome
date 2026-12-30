from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from redis.asyncio import Redis
    from redis.commands.core import AsyncScript

import secrets
import time
from app.infrastructure.redis.client import get_redis_client


class RateLimiter:
    LUA_SCRIPT = """
        local key = KEYS[1]
        local limit = tonumber(ARGV[1])
        local window = tonumber(ARGV[2])
        local now = tonumber(ARGV[3])
        local member = ARGV[4]

        redis.call('ZREMRANGEBYSCORE', key, '-inf', now - window)
        local count = redis.call('ZCARD', key)

        if count < limit then
            redis.call('ZADD', key, now, member)
            redis.call('EXPIRE', key, math.max(1, math.ceil(window)))
            return 1
        else
            return 0
        end
    """

    def __init__(self) -> None:
        self._script: AsyncScript | None = None
        self._script_pool: object = None

    async def _get_script(self, client: "Redis") -> "AsyncScript":
        pool = getattr(client, 'connection_pool', None)
        if self._script is None or self._script_pool is not pool:
            self._script = client.register_script(self.LUA_SCRIPT)
            self._script_pool = pool
        return self._script

    async def is_allowed(self, key: str, limit: int, window: int) -> bool:
        """Sliding-window rate check; fails open when Redis is unconfigured."""
        client = get_redis_client()
        if client is None:
            return True
        script = await self._get_script(client)
        now = time.time()
        member = f"{now:.6f}:{secrets.token_hex(6)}"
        result = await script(keys=[key], args=[int(limit), max(1, int(window)), now, member])
        return bool(result == 1)


rate_limiter = RateLimiter()
