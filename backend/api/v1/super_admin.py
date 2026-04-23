from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from models.database import get_db, Store, User
from jose import jwt, JWTError
from config import settings
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime, timedelta

router = APIRouter(prefix="/super-admin", tags=["Super Admin"])

class StoreSubscriptionUpdate(BaseModel):
    is_paid: bool
    subscription_type: Optional[str] = None # '3months', '6months', '1year'

class StoreResponse(BaseModel):
    id: int
    name: str
    is_paid: bool
    subscription_type: Optional[str]
    subscription_expires_at: Optional[datetime]
    created_at: datetime
    admin_email: Optional[str]

async def get_current_user(request: Request):
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing token")
    token = auth_header.split(" ")[1]
    try:
        payload = jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=["HS256"])
        return payload
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")

async def check_super_admin(current_user: dict = Depends(get_current_user)):
    if current_user.get("role") != "super_admin":
        raise HTTPException(status_code=403, detail="Super Admin access required")
    return current_user

@router.get("/stores", response_model=List[StoreResponse])
async def list_stores(db: AsyncSession = Depends(get_db), _ = Depends(check_super_admin)):
    # Join with User to get admin email
    stmt = select(Store, User.email).outerjoin(User, (User.store_id == Store.id) & (User.role == "admin"))
    result = await db.execute(stmt)
    
    stores = []
    for row in result.all():
        store, email = row
        stores.append(StoreResponse(
            id=store.id,
            name=store.name,
            is_paid=store.is_paid,
            subscription_type=store.subscription_type,
            subscription_expires_at=store.subscription_expires_at,
            created_at=store.created_at,
            admin_email=email
        ))
    return stores

@router.put("/stores/{store_id}/subscription")
async def update_subscription(
    store_id: int, 
    body: StoreSubscriptionUpdate, 
    db: AsyncSession = Depends(get_db), 
    _ = Depends(check_super_admin)
):
    expires_at = None
    if body.is_paid and body.subscription_type:
        now = datetime.utcnow()
        if body.subscription_type == '3months':
            expires_at = now + timedelta(days=90)
        elif body.subscription_type == '6months':
            expires_at = now + timedelta(days=180)
        elif body.subscription_type == '1year':
            expires_at = now + timedelta(days=365)

    stmt = update(Store).where(Store.id == store_id).values(
        is_paid=body.is_paid,
        subscription_type=body.subscription_type,
        subscription_expires_at=expires_at
    )
    await db.execute(stmt)
    await db.commit()
    return {"status": "success", "message": "Subscription updated"}
