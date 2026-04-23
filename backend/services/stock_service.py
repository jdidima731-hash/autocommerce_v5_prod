"""
stock_service.py — External Stock API + Circuit Breaker + Redis Cache
"""

import asyncio
import json
import logging
from typing import Any

import httpx
import redis.asyncio as aioredis

from config import settings

logger = logging.getLogger(__name__)
from services.ai_guardrails import get_redis

CACHE_TTL = 300       # 5 minutes
CIRCUIT_FAIL_THRESHOLD = 3
CIRCUIT_RECOVER_SECONDS = 60


class StockService:
    """
    Fetches stock from an external API with:
    - Redis cache (TTL = 5 min)
    - Circuit breaker (opens after 3 consecutive failures)
    - Configurable per-store URL + encrypted API key
    """

    def __init__(self, base_url: str, api_key: str | None = None, method: str = "GET"):
        self.base_url = base_url.rstrip("/")
        self.headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self.method = method.upper()
        self._failures = 0
        self._state = "closed"  # closed | open | half-open

    async def get_stock(self, product_code: str) -> dict[str, Any]:
        """Returns {"qty": int, "price": float, "ok": bool}"""
        cache_key = f"stock:{self.base_url}:{product_code}"

        # 1. Cache hit
        cached = await (get_redis()).get(cache_key)
        if cached:
            return json.loads(cached)

        # 2. Circuit breaker open
        if self._state == "open":
            logger.warning("Stock circuit breaker OPEN — using fallback")
            return {"qty": -1, "price": 0.0, "ok": False, "source": "circuit_open"}

        # 3. Fetch from API
        try:
            url = (
                self.base_url.replace("{code}", product_code)
                if "{code}" in self.base_url
                else f"{self.base_url}/{product_code}"
            )
            async with httpx.AsyncClient(timeout=10.0) as http:
                resp = await http.request(self.method, url, headers=self.headers)
                resp.raise_for_status()
                data = resp.json()

            # Normalize response
            normalized = {
                "qty": int(data.get("quantity", data.get("qty", data.get("stock", 0)))),
                "price": float(data.get("price", data.get("unit_price", 0.0))),
                "ok": True,
                "source": "api",
            }

            # Cache success
            await (get_redis()).setex(cache_key, CACHE_TTL, json.dumps(normalized))

            self._failures = 0
            self._state = "closed"
            return normalized

        except Exception as e:
            self._failures += 1
            logger.error(f"StockService error ({self._failures}/{CIRCUIT_FAIL_THRESHOLD}): {e}")

            if self._failures >= CIRCUIT_FAIL_THRESHOLD:
                self._state = "open"
                asyncio.create_task(self._recover())

            return {"qty": -1, "price": 0.0, "ok": False, "source": "error", "error": str(e)}

    async def _recover(self):
        await asyncio.sleep(CIRCUIT_RECOVER_SECONDS)
        logger.info("Stock circuit breaker attempting HALF-OPEN recovery")
        self._state = "half-open"
        self._failures = 0

    async def invalidate_cache(self, product_code: str):
        await (get_redis()).delete(f"stock:{self.base_url}:{product_code}")
