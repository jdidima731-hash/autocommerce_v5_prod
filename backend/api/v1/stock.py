"""api/v1/stock.py — Product catalog + stock management"""

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from pydantic import BaseModel
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from middleware.tenant import current_tenant_id
from models.database import get_db, Product
from services.tasks import update_product_embedding

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/products", tags=["Products"])


# ─── Schemas ──────────────────────────────────────────────────────────────────
class ProductCreateRequest(BaseModel):
    name: str
    description: Optional[str] = None
    price: float
    stock_qty: int = 0
    category: Optional[str] = None
    external_code: Optional[str] = None
    tags: Optional[list[str]] = None
    image_url: Optional[str] = None


class ProductUpdateRequest(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    price: Optional[float] = None
    stock_qty: Optional[int] = None
    category: Optional[str] = None
    tags: Optional[list[str]] = None
    image_url: Optional[str] = None
    is_active: Optional[bool] = None


# ─── List products ────────────────────────────────────────────────────────────
@router.get("/")
async def list_products(
    q: Optional[str] = Query(None, description="Search by name/category"),
    category: Optional[str] = None,
    in_stock: bool = False,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    store_id = current_tenant_id.get()
    stmt = select(Product).where(Product.store_id == store_id, Product.is_active == True)

    if q:
        stmt = stmt.where(
            Product.name.ilike(f"%{q}%") | Product.description.ilike(f"%{q}%")
        )
    if category:
        stmt = stmt.where(Product.category == category)
    if in_stock:
        stmt = stmt.where(Product.stock_qty > 0)

    count_stmt = select(func.count()).select_from(
        stmt.subquery()
    )
    total = (await db.execute(count_stmt)).scalar()

    stmt = stmt.offset((page - 1) * limit).limit(limit)
    result = await db.execute(stmt)
    products = result.scalars().all()

    return {
        "items": [_serialize(p) for p in products],
        "total": total,
        "page": page,
    }


# ─── Get single product ───────────────────────────────────────────────────────
@router.get("/{product_id}")
async def get_product(product_id: int, db: AsyncSession = Depends(get_db)):
    store_id = current_tenant_id.get()
    result = await db.execute(
        select(Product).where(Product.id == product_id, Product.store_id == store_id)
    )
    product = result.scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return _serialize(product)


# ─── Create product ───────────────────────────────────────────────────────────
@router.post("/", status_code=201)
async def create_product(
    body: ProductCreateRequest,
    bg: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    store_id = current_tenant_id.get()
    product = Product(store_id=store_id, **body.model_dump())
    db.add(product)
    await db.commit()
    await db.refresh(product)

    # Async embedding generation
    bg.add_task(update_product_embedding.delay, product.id, store_id)

    return _serialize(product)


# ─── Update product ───────────────────────────────────────────────────────────
@router.patch("/{product_id}")
async def update_product(
    product_id: int,
    body: ProductUpdateRequest,
    bg: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    store_id = current_tenant_id.get()
    result = await db.execute(
        select(Product).where(Product.id == product_id, Product.store_id == store_id)
    )
    product = result.scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    for field, value in body.model_dump(exclude_none=True).items():
        setattr(product, field, value)

    await db.commit()

    # Re-embed if name/description changed
    if body.name or body.description or body.category or body.tags:
        bg.add_task(update_product_embedding.delay, product.id, store_id)

    return _serialize(product)


# ─── Delete product ───────────────────────────────────────────────────────────
@router.delete("/{product_id}", status_code=204)
async def delete_product(product_id: int, db: AsyncSession = Depends(get_db)):
    store_id = current_tenant_id.get()
    result = await db.execute(
        select(Product).where(Product.id == product_id, Product.store_id == store_id)
    )
    product = result.scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    product.is_active = False  # soft delete
    await db.commit()


# ─── Bulk stock update ───────────────────────────────────────────────────────
@router.post("/bulk-stock")
async def bulk_update_stock(
    updates: list[dict],  # [{product_id, stock_qty}]
    db: AsyncSession = Depends(get_db),
):
    store_id = current_tenant_id.get()
    updated = []
    for u in updates:
        result = await db.execute(
            select(Product).where(Product.id == u["product_id"], Product.store_id == store_id)
        )
        p = result.scalar_one_or_none()
        if p:
            p.stock_qty = u["stock_qty"]
            updated.append(p.id)
    await db.commit()
    return {"updated": updated, "count": len(updated)}


# ─── Serializer ──────────────────────────────────────────────────────────────
def _serialize(p: Product) -> dict:
    return {
        "id": p.id,
        "name": p.name,
        "description": p.description,
        "price": p.price,
        "stock_qty": p.stock_qty,
        "stock_reserved": getattr(p, "stock_reserved", 0),
        "stock_available": p.stock_qty - getattr(p, "stock_reserved", 0),  # E19: real available qty
        "category": p.category,
        "tags": p.tags,
        "external_code": p.external_code,
        "image_url": p.image_url,
        "is_active": p.is_active,
        "has_embedding": bool(p.embedding),
        "created_at": p.created_at.isoformat() if p.created_at else None,
    }
