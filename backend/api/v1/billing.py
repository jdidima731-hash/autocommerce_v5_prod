"""api/v1/billing.py — Usage quotas + onboarding checklist (E21 + E24)

E21: Per-store usage counters tracked in Redis.
     Quota limits configurable per plan (free / pro / enterprise).
E24: Onboarding checklist — readiness status per setup step.
"""

import logging
from typing import Optional

import redis.asyncio as aioredis
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from middleware.tenant import current_tenant_id
from models.database import get_db, Store, Product, Order, StorePhoneMapping

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/billing", tags=["Billing"])

# ─── Plan limits ──────────────────────────────────────────────────────────────
PLANS = {
    "free": {
        "monthly_messages": 100,
        "monthly_vision_calls": 20,
        "monthly_orders": 30,
        "max_products": 50,
    },
    "pro": {
        "monthly_messages": 2000,
        "monthly_vision_calls": 500,
        "monthly_orders": 500,
        "max_products": 1000,
    },
    "enterprise": {
        "monthly_messages": -1,     # unlimited
        "monthly_vision_calls": -1,
        "monthly_orders": -1,
        "max_products": -1,
    },
}

from services.ai_guardrails import get_redis


# ─── Usage tracking helpers ───────────────────────────────────────────────────
async def increment_usage(store_id: int, metric: str, amount: int = 1):
    """Increment a usage counter. Call from tasks/services."""
    from datetime import datetime
    month_key = datetime.utcnow().strftime("%Y-%m")
    key = f"usage:{store_id}:{metric}:{month_key}"
    await (get_redis()).incrby(key, amount)
    await (get_redis()).expire(key, 90 * 86400)   # keep 90 days


async def get_usage(store_id: int, metric: str) -> int:
    from datetime import datetime
    month_key = datetime.utcnow().strftime("%Y-%m")
    key = f"usage:{store_id}:{metric}:{month_key}"
    val = await (get_redis()).get(key)
    return int(val) if val else 0


async def check_quota(store_id: int, metric: str, plan: str = "free") -> dict:
    """Returns {allowed: bool, current: int, limit: int}"""
    limit = PLANS.get(plan, PLANS["free"]).get(metric, 0)
    if limit == -1:
        return {"allowed": True, "current": 0, "limit": -1}  # unlimited
    current = await get_usage(store_id, metric)
    return {"allowed": current < limit, "current": current, "limit": limit}


# ─── Usage dashboard ──────────────────────────────────────────────────────────
@router.get("/usage")
async def get_usage_dashboard(db: AsyncSession = Depends(get_db)):
    """E21: Current month usage + quota status per metric."""
    store_id = current_tenant_id.get()
    if not store_id:
        raise HTTPException(401, "No tenant context")

    result = await db.execute(select(Store).where(Store.id == store_id))
    store = result.scalar_one_or_none()
    if not store:
        raise HTTPException(404, "Store not found")

    # Determine plan (default to free until billing is integrated)
    plan = getattr(store, "plan", "free") or "free"
    limits = PLANS.get(plan, PLANS["free"])

    metrics = ["monthly_messages", "monthly_vision_calls", "monthly_orders"]
    usage = {}
    for m in metrics:
        current = await get_usage(store_id, m)
        limit = limits.get(m, 0)
        usage[m] = {
            "current": current,
            "limit": limit,
            "unlimited": limit == -1,
            "percent": round(current / limit * 100, 1) if limit > 0 else 0,
            "over_quota": current >= limit if limit > 0 else False,
        }

    return {
        "store_id": store_id,
        "plan": plan,
        "usage": usage,
    }


# ─── Onboarding checklist ─────────────────────────────────────────────────────
@router.get("/onboarding")
async def get_onboarding_checklist(db: AsyncSession = Depends(get_db)):
    """
    E24: Returns readiness status for each onboarding step.
    Frontend uses this to show guided setup wizard.
    """
    store_id = current_tenant_id.get()
    if not store_id:
        raise HTTPException(401, "No tenant context")

    result = await db.execute(select(Store).where(Store.id == store_id))
    store = result.scalar_one_or_none()
    if not store:
        raise HTTPException(404, "Store not found")

    # Step 1: Store configured (name + language set)
    store_configured = bool(store.name and store.language)

    # Step 2: WhatsApp connected (phone mapping exists)
    wa_result = await db.execute(
        select(StorePhoneMapping).where(
            StorePhoneMapping.store_id == store_id,
            StorePhoneMapping.is_active == True,
        )
    )
    whatsapp_connected = wa_result.scalar_one_or_none() is not None

    # Step 3: Payment configured (at least one provider)
    payment_configured = bool(store.payment_config and len(store.payment_config) > 0)

    # Step 4: First product added
    prod_count = (await db.execute(
        select(func.count()).select_from(Product).where(
            Product.store_id == store_id,
            Product.is_active == True,
        )
    )).scalar()
    first_product_added = (prod_count or 0) > 0

    # Step 5: First order received
    order_count = (await db.execute(
        select(func.count()).select_from(Order).where(Order.store_id == store_id)
    )).scalar()
    first_order_received = (order_count or 0) > 0

    steps = {
        "store_configured": store_configured,
        "whatsapp_connected": whatsapp_connected,
        "payment_configured": payment_configured,
        "first_product_added": first_product_added,
        "first_order_received": first_order_received,
    }

    completed = sum(1 for v in steps.values() if v)
    total = len(steps)
    ready_to_sell = all([store_configured, whatsapp_connected, payment_configured, first_product_added])

    return {
        "steps": steps,
        "completed": completed,
        "total": total,
        "percent": round(completed / total * 100),
        "ready_to_sell": ready_to_sell,
        "next_step": next((k for k, v in steps.items() if not v), None),
    }
