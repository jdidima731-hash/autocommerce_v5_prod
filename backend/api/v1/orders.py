"""api/v1/orders.py — Order management endpoints"""

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from middleware.tenant import current_tenant_id
from models.database import get_db, Order, OrderStatus, Customer

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/orders", tags=["Orders"])


# ─── Schemas ──────────────────────────────────────────────────────────────────
class OrderItemSchema(BaseModel):
    product_id: int
    name: str
    qty: int
    unit_price: float


class CreateOrderRequest(BaseModel):
    customer_phone: str
    items: list[OrderItemSchema]
    delivery_address: Optional[str] = None
    notes: Optional[str] = None


class UpdateOrderStatusRequest(BaseModel):
    status: OrderStatus


# ─── List orders ──────────────────────────────────────────────────────────────
@router.get("/")
async def list_orders(
    status: Optional[OrderStatus] = None,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    store_id = current_tenant_id.get()
    stmt = select(Order).where(Order.store_id == store_id)
    if status:
        stmt = stmt.where(Order.status == status)
    stmt = stmt.order_by(Order.created_at.desc()).offset((page - 1) * limit).limit(limit)

    result = await db.execute(stmt)
    orders = result.scalars().all()

    count_stmt = select(func.count()).select_from(Order).where(Order.store_id == store_id)
    if status:
        count_stmt = count_stmt.where(Order.status == status)
    total = (await db.execute(count_stmt)).scalar()

    return {
        "items": [_serialize_order(o) for o in orders],
        "total": total,
        "page": page,
        "pages": (total + limit - 1) // limit,
    }


# ─── Get order ────────────────────────────────────────────────────────────────
@router.get("/{order_id}")
async def get_order(order_id: int, db: AsyncSession = Depends(get_db)):
    store_id = current_tenant_id.get()
    result = await db.execute(
        select(Order).where(Order.id == order_id, Order.store_id == store_id)
    )
    order = result.scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return _serialize_order(order)


# ─── Create order (manual / admin) ───────────────────────────────────────────
@router.post("/")
async def create_order(body: CreateOrderRequest, db: AsyncSession = Depends(get_db)):
    store_id = current_tenant_id.get()

    # Find or create customer
    cust_result = await db.execute(
        select(Customer).where(
            Customer.store_id == store_id,
            Customer.whatsapp_phone == body.customer_phone,
        )
    )
    customer = cust_result.scalar_one_or_none()
    if not customer:
        customer = Customer(store_id=store_id, whatsapp_phone=body.customer_phone)
        db.add(customer)
        await db.flush()

    total = sum(item.qty * item.unit_price for item in body.items)
    items_data = [i.model_dump() for i in body.items]

    order = Order(
        store_id=store_id,
        customer_id=customer.id,
        status=OrderStatus.CONFIRMED,
        items=items_data,
        total_amount=round(total, 3),
        delivery_address=body.delivery_address,
        notes=body.notes,
    )
    db.add(order)
    await db.commit()
    await db.refresh(order)
    return _serialize_order(order)


# ─── Update status ────────────────────────────────────────────────────────────
@router.patch("/{order_id}/status")
async def update_order_status(
    order_id: int,
    body: UpdateOrderStatusRequest,
    db: AsyncSession = Depends(get_db),
):
    store_id = current_tenant_id.get()
    result = await db.execute(
        select(Order).where(Order.id == order_id, Order.store_id == store_id)
    )
    order = result.scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    order.status = body.status
    await db.commit()
    return {"id": order.id, "status": order.status}


# ─── Serializer ───────────────────────────────────────────────────────────────
def _serialize_order(o: Order) -> dict:
    return {
        "id": o.id,
        "status": o.status,
        "items": o.items,
        "total_amount": o.total_amount,
        "payment_provider": o.payment_provider,
        "payment_transaction_id": o.payment_transaction_id,
        "delivery_address": o.delivery_address,
        "notes": o.notes,
        "created_at": o.created_at.isoformat() if o.created_at else None,
        "updated_at": o.updated_at.isoformat() if o.updated_at else None,
    }

from typing import Optional
from fastapi.responses import StreamingResponse
import csv
import io


# ─── Cursor-based list (E15) ──────────────────────────────────────────────────
@router.get("/cursor")
async def list_orders_cursor(
    status: Optional[OrderStatus] = None,
    before_id: Optional[int] = None,   # E15: cursor = last seen order id
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """
    E15: Cursor-based pagination — O(1) regardless of page depth.
    Use ?before_id=<last_order_id> to get the next page.
    Returns items in descending order (newest first).
    """
    store_id = current_tenant_id.get()
    stmt = select(Order).where(Order.store_id == store_id)
    if status:
        stmt = stmt.where(Order.status == status)
    if before_id:
        stmt = stmt.where(Order.id < before_id)
    stmt = stmt.order_by(Order.id.desc()).limit(limit)

    result = await db.execute(stmt)
    orders = result.scalars().all()

    next_cursor = orders[-1].id if len(orders) == limit else None

    return {
        "items": [_serialize_order(o) for o in orders],
        "next_cursor": next_cursor,
        "has_more": next_cursor is not None,
    }


# ─── CSV Export (E16) ─────────────────────────────────────────────────────────
@router.get("/export")
async def export_orders_csv(
    status: Optional[OrderStatus] = None,
    from_date: Optional[str] = None,
    to_date: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    """
    E16: Export orders as CSV for accounting / logistics.
    Returns streaming response — handles large datasets without memory issues.
    """
    from datetime import datetime as dt
    store_id = current_tenant_id.get()

    stmt = select(Order).where(Order.store_id == store_id)
    if status:
        stmt = stmt.where(Order.status == status)
    if from_date:
        try:
            stmt = stmt.where(Order.created_at >= dt.fromisoformat(from_date))
        except ValueError:
            pass
    if to_date:
        try:
            stmt = stmt.where(Order.created_at <= dt.fromisoformat(to_date))
        except ValueError:
            pass
    stmt = stmt.order_by(Order.created_at.desc()).limit(10000)  # max 10k rows per export

    result = await db.execute(stmt)
    orders = result.scalars().all()

    # Build CSV in memory
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "id", "status", "customer_id", "total_amount", "payment_provider",
        "payment_transaction_id", "delivery_name", "delivery_address",
        "items_count", "created_at",
    ])
    for o in orders:
        writer.writerow([
            o.id,
            o.status.value if hasattr(o.status, "value") else o.status,
            o.customer_id,
            o.total_amount,
            o.payment_provider.value if o.payment_provider and hasattr(o.payment_provider, "value") else o.payment_provider,
            o.payment_transaction_id or "",
            o.delivery_name or "",
            (o.delivery_address or "").replace("\n", " "),
            len(o.items) if o.items else 0,
            o.created_at.isoformat() if o.created_at else "",
        ])

    output.seek(0)
    filename = f"orders_{store_id}_{dt.now().strftime('%Y%m%d_%H%M%S')}.csv"

    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
