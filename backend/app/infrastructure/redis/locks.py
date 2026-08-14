import asyncio
import secrets
import time
from app.infrastructure.redis.client import get_redis_client

class DistributedLock:
    def __init__(self, key: str, ttl_ms: int = 30000):
        self.key = key
        self.ttl_ms = ttl_ms
        self._token: str | None = None
        self.LUA_RELEASE_SCRIPT = """
            if redis.call("get", KEYS[1]) == ARGV[1] then
                return redis.call("del", KEYS[1])
            else
                return 0
            end
        """
    
    async def acquire(self, timeout_ms: int = 5000) -> bool:
        self._token = secrets.token_hex(16)
        client = get_redis_client()
        deadline = time.monotonic() + timeout_ms / 1000
        while time.monotonic() < deadline:
            ok = await client.set(self.key, self._token, nx=True, px=self.ttl_ms)
            if ok:
                return True
            await asyncio.sleep(0.1)
        return False
    
    async def release(self) -> None:
        if self._token:
            client = get_redis_client()
            await client.eval(self.LUA_RELEASE_SCRIPT, 1, self.key, self._token)
            self._token = None
    
    async def __aenter__(self):
        acquired = await self.acquire()
        if not acquired:
            raise TimeoutError(f"Could not acquire lock for {self.key}")
        return self
        
    async def __aexit__(self, *_):
        await self.release()

def index_job_lock(repository_id: str) -> DistributedLock:
    return DistributedLock(f'lock:index:{repository_id}', ttl_ms=3600000)  # 1 hour max
