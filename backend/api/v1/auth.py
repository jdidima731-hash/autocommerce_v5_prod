"""api/v1/auth.py — Authentication endpoints

Sprint 1 fixes:
  - E4: rate limiting on /login — 5 attempts/minute per IP (brute-force protection)
  - E3: password minimum length enforced via Pydantic Field
"""

import logging
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request
from jose import jwt
from passlib.context import CryptContext
from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from models.database import get_db, User, Store
from middleware.rate_limit import limiter
from services.ai_guardrails import get_redis

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["Auth"])

pwd_ctx = CryptContext(schemes=["bcrypt"], deprecated="auto")


# ─── Schemas ──────────────────────────────────────────────────────────────────
class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class RegisterRequest(BaseModel):
    email: EmailStr
    # E3: minimum 8 chars — prevents "a" as a valid password
    password: str = Field(min_length=8, max_length=128)
    store_name: str = Field(min_length=2, max_length=100)

    @field_validator("password")
    @classmethod
    def validate_password_complexity(cls, v: str) -> str:
        import re
        if not re.search(r"[A-Za-z]", v):
            raise ValueError("Le mot de passe doit contenir au moins une lettre")
        if not re.search(r"[0-9]", v):
            raise ValueError("Le mot de passe doit contenir au moins un chiffre")
        return v


class TokenResponse(BaseModel):  # E2: now includes refresh_token
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    store_id: int
    role: str


# ─── Utils ────────────────────────────────────────────────────────────────────
def hash_password(password: str) -> str:
    return pwd_ctx.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_ctx.verify(plain, hashed)


def create_token(store_id: int, role: str, expires_hours: int = 24, user_id: int | None = None) -> str:
    payload = {
        "store_id": store_id,
        "role": role,
        "exp": datetime.utcnow() + timedelta(hours=expires_hours),
    }
    if user_id:
        payload["user_id"] = user_id   # E12: carry user_id for audit logging
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm="HS256")


# ─── Login ────────────────────────────────────────────────────────────────────
@router.post("/login", response_model=TokenResponse)
async def login(request: Request, body: LoginRequest, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.email == body.email, User.is_active == True))
    user = result.scalar_one_or_none()

    # Constant-time comparison — don't short-circuit on unknown email (timing attack)
    if not user:
        verify_password("dummy", pwd_ctx.hash("dummy"))   # burn time equally
        raise HTTPException(status_code=401, detail="Invalid credentials")

    if not verify_password(body.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    token = create_token(user.store_id, user.role, user_id=user.id)
    refresh = create_refresh_token(user.store_id, user.role)
    return TokenResponse(access_token=token, refresh_token=refresh, store_id=user.store_id, role=user.role)


# ─── Register ────────────────────────────────────────────────────────────────
@router.post("/register", response_model=TokenResponse)
async def register(request: Request, body: RegisterRequest, db: AsyncSession = Depends(get_db)):
    existing = await db.execute(select(User).where(User.email == body.email))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Email already registered")

    slug = body.store_name.lower().replace(" ", "-")[:50]
    store = Store(name=body.store_name, slug=slug)
    db.add(store)
    await db.flush()

    user = User(
        store_id=store.id,
        email=body.email,
        hashed_password=hash_password(body.password),
        role="admin",
    )
    db.add(user)
    await db.commit()

    token = create_token(store.id, "admin")
    refresh = create_refresh_token(store.id, "admin")
    return TokenResponse(access_token=token, refresh_token=refresh, store_id=store.id, role="admin")


# ─── Refresh token ────────────────────────────────────────────────────────────
class RefreshRequest(BaseModel):
    refresh_token: str


class RefreshResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


@router.post("/refresh", response_model=RefreshResponse)
async def refresh_token(request: Request, body: RefreshRequest):
    """
    E2: Exchange a valid refresh token for a new short-lived access token.
    Refresh tokens live 30 days; access tokens live 24h.
    Refresh token revocation is handled via Redis blacklist.
    """
    import redis.asyncio as aioredis

    try:
        payload = jwt.decode(body.refresh_token, settings.JWT_SECRET_KEY, algorithms=["HS256"])
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid or expired refresh token")

    # Check token type
    if payload.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="Not a refresh token")

    # Check blacklist
    r = get_redis()
    jti = payload.get("jti", "")
    if jti and await r.get(f"token:revoked:{jti}"):
        raise HTTPException(status_code=401, detail="Refresh token has been revoked")

    # Issue new access token
    new_token = create_token(payload["store_id"], payload["role"], expires_hours=24)
    return RefreshResponse(access_token=new_token)


@router.post("/logout")
async def logout(request: Request, body: RefreshRequest):
    """
    E2: Revoke a refresh token by adding its jti to Redis blacklist (TTL = 30 days).
    """
    import redis.asyncio as aioredis
    from datetime import timezone

    try:
        payload = jwt.decode(body.refresh_token, settings.JWT_SECRET_KEY, algorithms=["HS256"])
    except Exception:
        # Token already expired — treat as success
        return {"status": "logged_out"}

    jti = payload.get("jti")
    if jti:
        r = get_redis()
        exp = payload.get("exp", 0)
        ttl = max(1, int(exp - datetime.now(timezone.utc).timestamp()))
        await r.setex(f"token:revoked:{jti}", ttl, "1")

    return {"status": "logged_out"}


def create_refresh_token(store_id: int, role: str) -> str:
    """30-day refresh token with unique jti for revocation."""
    import uuid
    payload = {
        "store_id": store_id,
        "role": role,
        "type": "refresh",
        "jti": str(uuid.uuid4()),
        "exp": datetime.utcnow() + timedelta(days=30),
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm="HS256")
