"""redis_lock.py — Distributed lock for idempotent webhook processing"""

import redis.asyncio as aioredis
from config import settings

# SaaS Fix: Lazy initialization for Redis to avoid event loop issues at import time
_redis_client = None

def get_redis():
    global _redis_client
    if _redis_client is None:
        _redis_client = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
    return _redis_client


class DistributedLock:
    async def acquire(self, key: str, ttl: int = 300) -> bool:
        """Returns True if lock acquired (i.e. first time seeing this key)."""
        return bool(await (get_redis()).set(f"lock:{key}", "1", nx=True, ex=ttl))

    async def release(self, key: str):
        await (get_redis()).delete(f"lock:{key}")

    async def is_locked(self, key: str) -> bool:
        return bool(await (get_redis()).exists(f"lock:{key}"))


lock_service = DistributedLock()
