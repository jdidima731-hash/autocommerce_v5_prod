"""api/v1/health.py — Detailed health checks (P2-B)"""

import logging
import time

from fastapi import APIRouter
from sqlalchemy import text

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/health", tags=["Health"])


@router.get("/")
async def health_simple():
    """Fast liveness probe — just confirms the process is alive."""
    return {"status": "ok", "version": "5.0.0"}


@router.get("/detailed")
async def health_detailed():
    """
    Full readiness probe — checks DB, Redis, and Celery queue depth.
    Returns HTTP 200 with per-component status.
    Intended for monitoring systems (Prometheus, UptimeRobot, etc.)
    """
    results = {}
    overall = "ok"

    # ── Database ──────────────────────────────────────────────────────────────
    try:
        from models.database import AsyncSessionLocal
        t0 = time.monotonic()
        async with AsyncSessionLocal() as session:
            await session.execute(text("SELECT 1"))
        results["database"] = {
            "status": "ok",
            "latency_ms": round((time.monotonic() - t0) * 1000, 1),
        }
    except Exception as e:
        results["database"] = {"status": "error", "detail": str(e)}
        overall = "degraded"

    # ── Redis ─────────────────────────────────────────────────────────────────
    try:
        import redis.asyncio as aioredis
        from config import settings
        t0 = time.monotonic()
        r = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
        await r.ping()
        await r.aclose()
        results["redis"] = {
            "status": "ok",
            "latency_ms": round((time.monotonic() - t0) * 1000, 1),
        }
    except Exception as e:
        results["redis"] = {"status": "error", "detail": str(e)}
        overall = "degraded"

    # ── Celery queue depth ────────────────────────────────────────────────────
    try:
        import redis.asyncio as aioredis
        from config import settings
        r = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
        queues = ["whatsapp", "payments", "embeddings", "celery"]
        queue_depths = {}
        for q in queues:
            depth = await r.llen(q)
            queue_depths[q] = depth
            if depth > 1000:
                overall = "degraded"
        await r.aclose()
        results["celery_queues"] = {"status": "ok", "depths": queue_depths}
    except Exception as e:
        results["celery_queues"] = {"status": "unknown", "detail": str(e)}

    # ── OpenAI connectivity (lightweight) ────────────────────────────────────
    try:
        from config import settings
        results["openai"] = {
            "status": "configured" if settings.OPENAI_API_KEY.startswith("sk-") else "misconfigured"
        }
    except Exception as e:
        results["openai"] = {"status": "error", "detail": str(e)}

    return {
        "status": overall,
        "components": results,
        "timestamp": time.time(),
    }


@router.get("/db")
async def health_db():
    try:
        from models.database import AsyncSessionLocal
        async with AsyncSessionLocal() as session:
            await session.execute(text("SELECT 1"))
        return {"status": "ok"}
    except Exception as e:
        return {"status": "error", "detail": str(e)}


@router.get("/redis")
async def health_redis():
    try:
        import redis.asyncio as aioredis
        from config import settings
        r = aioredis.from_url(settings.REDIS_URL)
        await r.ping()
        await r.aclose()
        return {"status": "ok"}
    except Exception as e:
        return {"status": "error", "detail": str(e)}
