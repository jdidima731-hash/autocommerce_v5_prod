"""api/v1/conversations.py — Conversation history + FSM log viewer (P1-C)"""

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func, desc
from sqlalchemy.ext.asyncio import AsyncSession

from middleware.tenant import current_tenant_id
from models.database import get_db, Customer, WhatsAppMessage, ConversationLog, Order

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/conversations", tags=["Conversations"])


# ─── List customers with conversation stats ───────────────────────────────────
@router.get("/")
async def list_conversations(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    q: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    store_id = current_tenant_id.get()
    if not store_id:
        raise HTTPException(401, "No tenant context")

    stmt = select(Customer).where(Customer.store_id == store_id)
    if q:
        stmt = stmt.where(
            Customer.whatsapp_phone.ilike(f"%{q}%") |
            Customer.name.ilike(f"%{q}%")
        )
    stmt = stmt.order_by(desc(Customer.last_message_at)).offset((page - 1) * limit).limit(limit)

    result = await db.execute(stmt)
    customers = result.scalars().all()

    count_result = await db.execute(
        select(func.count()).select_from(Customer).where(Customer.store_id == store_id)
    )
    total = count_result.scalar()

    return {
        "items": [_serialize_customer(c) for c in customers],
        "total": total,
        "page": page,
    }


# ─── Get customer messages ────────────────────────────────────────────────────
@router.get("/{customer_id}/messages")
async def get_customer_messages(
    customer_id: int,
    limit: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
):
    store_id = current_tenant_id.get()
    if not store_id:
        raise HTTPException(401, "No tenant context")

    cust_result = await db.execute(
        select(Customer).where(Customer.id == customer_id, Customer.store_id == store_id)
    )
    customer = cust_result.scalar_one_or_none()
    if not customer:
        raise HTTPException(404, "Customer not found")

    msg_result = await db.execute(
        select(WhatsAppMessage)
        .where(WhatsAppMessage.store_id == store_id, WhatsAppMessage.from_phone == customer.whatsapp_phone)
        .order_by(desc(WhatsAppMessage.created_at))
        .limit(limit)
    )
    messages = msg_result.scalars().all()

    return {
        "customer": _serialize_customer(customer),
        "messages": [_serialize_message(m) for m in reversed(messages)],
    }


# ─── Get FSM transition log ───────────────────────────────────────────────────
@router.get("/{customer_id}/fsm-log")
async def get_fsm_log(
    customer_id: int,
    limit: int = Query(30, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    store_id = current_tenant_id.get()
    if not store_id:
        raise HTTPException(401, "No tenant context")

    result = await db.execute(
        select(ConversationLog)
        .where(ConversationLog.store_id == store_id, ConversationLog.customer_id == customer_id)
        .order_by(desc(ConversationLog.created_at))
        .limit(limit)
    )
    logs = result.scalars().all()

    return [
        {
            "id": log.id,
            "from_state": log.from_state,
            "to_state": log.to_state,
            "trigger": log.trigger,
            "order_id": log.order_id,
            "payload": log.payload,
            "created_at": log.created_at.isoformat() if log.created_at else None,
        }
        for log in logs
    ]


# ─── Get customer orders ──────────────────────────────────────────────────────
@router.get("/{customer_id}/orders")
async def get_customer_orders(
    customer_id: int,
    db: AsyncSession = Depends(get_db),
):
    store_id = current_tenant_id.get()
    if not store_id:
        raise HTTPException(401, "No tenant context")

    result = await db.execute(
        select(Order)
        .where(Order.store_id == store_id, Order.customer_id == customer_id)
        .order_by(desc(Order.created_at))
    )
    orders = result.scalars().all()

    return [
        {
            "id": o.id,
            "status": o.status,
            "total_amount": o.total_amount,
            "payment_provider": o.payment_provider,
            "items": o.items,
            "created_at": o.created_at.isoformat() if o.created_at else None,
        }
        for o in orders
    ]


# ─── Serializers ──────────────────────────────────────────────────────────────
def _serialize_customer(c: Customer) -> dict:
    state = c.conversation_state or {}
    return {
        "id": c.id,
        "whatsapp_phone": c.whatsapp_phone,
        "name": c.name,
        "language": c.language,
        "fsm_state": state.get("fsm_state", "idle"),
        "last_emotion": c.last_emotion,
        "preferences": c.preferences,
        "last_message_at": c.last_message_at.isoformat() if c.last_message_at else None,
        "created_at": c.created_at.isoformat() if c.created_at else None,
    }


def _serialize_message(m: WhatsAppMessage) -> dict:
    return {
        "id": m.id,
        "wa_message_id": m.wa_message_id,
        "message_type": m.message_type,
        "content": m.content,
        "ai_response": m.ai_response,
        "ai_analysis": m.ai_analysis,
        "processed": m.processed,
        "created_at": m.created_at.isoformat() if m.created_at else None,
    }
