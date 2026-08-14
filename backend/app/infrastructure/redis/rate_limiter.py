from app.infrastructure.redis.client import get_redis_client
import time

class RateLimiter:
    LUA_SCRIPT = """
        local key = KEYS[1]
        local limit = tonumber(ARGV[1])
        local window = tonumber(ARGV[2])
        local now = tonumber(ARGV[3])
        
        redis.call('ZREMRANGEBYSCORE', key, 0, now - window)
        local count = redis.call('ZCARD', key)
        
        if count < limit then
            redis.call('ZADD', key, now, now)
            redis.call('EXPIRE', key, window)
            return 1
        else
            return 0
        end
    """
    
    def __init__(self):
        self._script = None

    async def _get_script(self, client):
        if self._script is None:
            self._script = client.register_script(self.LUA_SCRIPT)
        return self._script

    async def is_allowed(self, key: str, limit: int, window: int) -> bool:
        client = get_redis_client()
        script = await self._get_script(client)
        now = int(time.time())
        result = await script(keys=[key], args=[limit, window, now])
        return result == 1

rate_limiter = RateLimiter()
