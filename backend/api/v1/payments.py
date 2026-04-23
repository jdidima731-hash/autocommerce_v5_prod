"""api/v1/payments.py — Payment webhooks + order payment initiation

Hotfix applied:
  - C1: reconcile_payment cross-check moved to task layer (provider + store filter)
  - C3: removed bg.add_task() wrapper around .delay() — call Celery directly
  - T2: provider field uses Literal enum — no arbitrary string injection
  - T3: Flouci signature skip on missing config now REJECTS instead of proceeding
"""

import hashlib
import hmac
import json
import logging
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from models.database import get_db, Order, OrderStatus, Store
from services.payment_factory import PaymentFactory
from services.redis_lock import lock_service
from services.tasks import reconcile_payment
from middleware.tenant import current_tenant_id

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/payments", tags=["Payments"])

SUPPORTED_PROVIDERS = ("flouci", "clix", "tnpay", "cash")


# ─── Schemas ──────────────────────────────────────────────────────────────────
class PaymentIntentRequest(BaseModel):
    order_id: int
    # T2 FIX: Literal prevents arbitrary string injection
    provider: Literal["flouci", "clix", "tnpay", "cash"]


# ─── Helpers ──────────────────────────────────────────────────────────────────
def _decrypt_cfg(raw_cfg: dict) -> dict:
    decrypted = {}
    for k, v in raw_cfg.items():
        if isinstance(v, str) and v.startswith("enc_"):
            try:
                decrypted[k] = settings.decrypt(v[4:])
            except Exception:
                logger.error(f"Failed to decrypt payment config field '{k}'")
                raise HTTPException(status_code=500, detail="Payment config decryption failed")
        else:
            decrypted[k] = v
    return decrypted


async def _load_store_payment_cfg(db: AsyncSession, store_id: int, provider: str) -> dict:
    result = await db.execute(select(Store).where(Store.id == store_id))
    store = result.scalar_one_or_none()
    if not store or not store.payment_config:
        raise HTTPException(status_code=400, detail="No payment configuration for this store")
    raw_cfg = store.payment_config.get(provider)
    if not raw_cfg:
        raise HTTPException(
            status_code=400,
            detail=f"Provider '{provider}' not configured. Available: {list(store.payment_config.keys())}",
        )
    return _decrypt_cfg(raw_cfg)


# ─── Create payment intent ────────────────────────────────────────────────────
@router.post("/intent")
async def create_payment_intent(
    body: PaymentIntentRequest,
    db: AsyncSession = Depends(get_db),
):
    store_id = current_tenant_id.get()
    if not store_id:
        raise HTTPException(status_code=401, detail="No tenant context")

    result = await db.execute(
        select(Order).where(Order.id == body.order_id, Order.store_id == store_id)
    )
    order = result.scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.status != OrderStatus.CONFIRMED:
        raise HTTPException(status_code=400, detail=f"Order must be 'confirmed', got '{order.status}'")

    provider_cfg = await _load_store_payment_cfg(db, store_id, body.provider)
    adapter = PaymentFactory.get(body.provider, provider_cfg)
    intent = await adapter.create_intent(order.total_amount, str(order.id))

    order.payment_provider = body.provider
    await db.commit()
    return {"order_id": order.id, "amount": order.total_amount, **intent}


# ─── Flouci webhook ───────────────────────────────────────────────────────────
@router.post("/webhook/flouci")
async def flouci_webhook(request: Request, db: AsyncSession = Depends(get_db)):
    body = await request.body()
    sig = request.headers.get("X-Flouci-Signature", "")
    data = json.loads(body)

    event_id = data.get("id") or data.get("event_id", "")
    order_id = str(data.get("order_id", ""))
    transaction_id = data.get("transaction_id", "")
    status = data.get("status", "")

    if not event_id or not order_id:
        raise HTTPException(status_code=400, detail="Missing event_id or order_id")

    # Idempotency lock
    if not await lock_service.acquire(f"payment:flouci:{event_id}", ttl=172800):
        return {"status": "duplicate_ignored"}

    # T3 FIX: signature failure on missing config now REJECTS instead of proceeding
    if sig:
        order_result = await db.execute(select(Order).where(Order.id == int(order_id)))
        order = order_result.scalar_one_or_none()
        if order:
            try:
                provider_cfg = await _load_store_payment_cfg(db, order.store_id, "flouci")
                secret = provider_cfg.get("secret_key", "")
                if not secret:
                    logger.error(f"Flouci secret_key missing for store {order.store_id} — rejecting webhook")
                    raise HTTPException(status_code=401, detail="Payment provider not properly configured")
                expected_sig = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
                if not hmac.compare_digest(sig, expected_sig):
                    logger.warning(f"Flouci invalid signature for event {event_id} — rejecting")
                    raise HTTPException(status_code=401, detail="Invalid Flouci signature")
            except HTTPException:
                raise
            except Exception as e:
                # Config load failed — reject, do not process unverified webhook
                logger.error(f"Flouci signature check failed: {e} — rejecting webhook")
                raise HTTPException(status_code=401, detail="Signature verification failed")

    # C3 FIX: call .delay() directly — no BackgroundTasks wrapper around Celery
    reconcile_payment.delay("flouci", transaction_id, event_id, order_id, status)
    return {"status": "queued"}


# ─── Clix webhook ─────────────────────────────────────────────────────────────
@router.post("/webhook/clix")
async def clix_webhook(request: Request):
    body = await request.body()
    data = json.loads(body)

    event_id = data.get("transaction_id", "")
    order_id = str(data.get("reference", ""))
    status = data.get("status", "")

    if not event_id or not order_id:
        raise HTTPException(status_code=400, detail="Missing transaction_id or reference")

    if not await lock_service.acquire(f"payment:clix:{event_id}", ttl=172800):
        return {"status": "duplicate_ignored"}

    # C3 FIX: direct Celery dispatch
    reconcile_payment.delay("clix", event_id, event_id, order_id, status)
    return {"status": "queued"}


# ─── TnPay webhook ────────────────────────────────────────────────────────────
@router.post("/webhook/tnpay")
async def tnpay_webhook(request: Request, db: AsyncSession = Depends(get_db)):
    body = await request.body()
    data = json.loads(body)

    event_id = data.get("transaction_id", "")
    order_id = str(data.get("order_id", ""))
    status = data.get("status", "")

    if not event_id or not order_id:
        raise HTTPException(status_code=400, detail="Missing transaction_id or order_id")

    # E25: TnPay token verification via Authorization header or webhook_token in payload
    order_result = await db.execute(select(Order).where(Order.id == int(order_id)))
    order_obj = order_result.scalar_one_or_none()
    if order_obj:
        try:
            cfg = await _load_store_payment_cfg(db, order_obj.store_id, "tnpay")
            expected_token = cfg.get("webhook_token", "")
            if expected_token:
                received_token = (
                    request.headers.get("X-TnPay-Token", "") or
                    data.get("webhook_token", "")
                )
                if not received_token or not hmac.compare_digest(received_token, expected_token):
                    logger.warning(f"TnPay webhook invalid token for order {order_id}")
                    raise HTTPException(status_code=401, detail="Invalid TnPay webhook token")
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"TnPay token check error: {e} — rejecting")
            raise HTTPException(status_code=401, detail="TnPay verification failed")

    if not await lock_service.acquire(f"payment:tnpay:{event_id}", ttl=172800):
        return {"status": "duplicate_ignored"}

    reconcile_payment.delay("tnpay", event_id, event_id, order_id, status)
    return {"status": "queued"}
