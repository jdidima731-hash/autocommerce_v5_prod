"""ai_guardrails.py — Rate limiting, prompt injection defense, response caching"""

import hashlib
import logging
import re

import redis.asyncio as aioredis

from config import settings

logger = logging.getLogger(__name__)
# SaaS Fix: Lazy initialization for Redis to avoid event loop issues at import time
_redis_client = None

def get_redis():
    global _redis_client
    if _redis_client is None:
        _redis_client = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
    return _redis_client

DANGEROUS_PATTERNS = re.compile(
    r"(ignore\s+all|system\s+prompt|override\s+rules|oublie\s+tes\s+instructions|"
    r"drop\s+table|exec\s*\(|<script|hack|jailbreak)",
    re.IGNORECASE,
)


class AIGuardrails:
    def is_safe(self, text: str) -> bool:
        """Returns False if prompt injection / dangerous content detected."""
        return not DANGEROUS_PATTERNS.search(text)

    async def check_rate_limit(
        self, tenant_id: int, limit: int = 50, window: int = 3600
    ) -> bool:
        """Returns True if under limit, False if exceeded."""
        key = f"ai:rl:{tenant_id}"
        current = await (get_redis()).get(key)
        if current and int(current) >= limit:
            logger.warning(f"AI rate limit exceeded for tenant {tenant_id}")
            return False
        pipe = (get_redis()).pipeline()
        pipe.incr(key)
        pipe.expire(key, window)
        await pipe.execute()
        return True

    async def get_cached_response(self, prompt: str) -> str | None:
        key = f"ai:cache:{hashlib.md5(prompt.encode()).hexdigest()}"
        return await (get_redis()).get(key)

    async def cache_response(self, prompt: str, answer: str, ttl: int = 1800):
        key = f"ai:cache:{hashlib.md5(prompt.encode()).hexdigest()}"
        await (get_redis()).setex(key, ttl, answer)


guardrails = AIGuardrails()
