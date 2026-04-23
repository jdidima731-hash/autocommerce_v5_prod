"""api/v1/settings.py — Store settings, WhatsApp config, Payment config, Users (P1-C)"""

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, EmailStr
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings as app_settings
from middleware.tenant import current_tenant_id, current_user_role
from middleware.current_user import current_user_id as _current_user_id
from models.database import get_db, Store, User, AuditLog
from api.v1.auth import hash_password

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/settings", tags=["Settings"])


def _require_admin():
    """C4 FIX: inline admin check — raises 403 if not admin role."""
    role = current_user_role.get()
    if role != "admin":
        raise HTTPException(status_code=403, detail="Admin role required for this operation")


# ─── Schemas ──────────────────────────────────────────────────────────────────
class StoreSettingsUpdate(BaseModel):
    name: Optional[str] = None
    language: Optional[str] = None
    timezone: Optional[str] = None
    logo_url: Optional[str] = None
    support_email: Optional[str] = None
    ai_agent_prompt: Optional[str] = None
    order_confirmation_msg: Optional[str] = None
    post_payment_msg: Optional[str] = None
    conversation_timeout_min: Optional[int] = None
    stock_api_url: Optional[str] = None


class WhatsAppCredentialsUpdate(BaseModel):
    """E23: Per-store WhatsApp credentials."""
    access_token: str
    phone_number_id: str


class PaymentProviderConfig(BaseModel):
    provider: str          # flouci | clix | tnpay | cash
    api_key: Optional[str] = None
    secret_key: Optional[str] = None
    sandbox: bool = False
    enabled: bool = True


class InviteUserRequest(BaseModel):
    email: EmailStr
    password: str
    role: str = "viewer"   # admin | viewer


class UpdateUserRoleRequest(BaseModel):
    role: str


# ─── Audit helper ─────────────────────────────────────────────────────────────
async def _audit(db: AsyncSession, store_id: int, user_id: int | None,
                 action: str, resource_type: str = None, resource_id: str = None,
                 detail: dict = None, request: Request = None):
    ip = None
    if request:
        ip = request.client.host if request.client else None
    log = AuditLog(
        store_id=store_id, user_id=user_id, action=action,
        resource_type=resource_type, resource_id=resource_id,
        detail=detail, ip_address=ip,
    )
    db.add(log)


# ─── GET store settings ───────────────────────────────────────────────────────
@router.get("/store")
async def get_store_settings(db: AsyncSession = Depends(get_db)):
    store_id = current_tenant_id.get()
    if not store_id:
        raise HTTPException(401, "No tenant context")
    result = await db.execute(select(Store).where(Store.id == store_id))
    store = result.scalar_one_or_none()
    if not store:
        raise HTTPException(404, "Store not found")
    return _serialize_store(store)


# ─── UPDATE store settings ────────────────────────────────────────────────────
@router.patch("/store")
async def update_store_settings(
    body: StoreSettingsUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    _require_admin()  # C4 FIX: viewers cannot mutate store settings
    store_id = current_tenant_id.get()
    if not store_id:
        raise HTTPException(401, "No tenant context")

    result = await db.execute(select(Store).where(Store.id == store_id))
    store = result.scalar_one_or_none()
    if not store:
        raise HTTPException(404, "Store not found")

    updated_fields = {}
    for field, value in body.model_dump(exclude_none=True).items():
        setattr(store, field, value)
        updated_fields[field] = value

    await _audit(db, store_id, _current_user_id.get(), "store.update", "store", str(store_id), updated_fields, request)
    await db.commit()
    return _serialize_store(store)


# ─── Payment config ───────────────────────────────────────────────────────────
@router.get("/payments")
async def get_payment_config(db: AsyncSession = Depends(get_db)):
    """Return payment config with keys masked."""
    store_id = current_tenant_id.get()
    if not store_id:
        raise HTTPException(401, "No tenant context")
    result = await db.execute(select(Store).where(Store.id == store_id))
    store = result.scalar_one_or_none()
    if not store:
        raise HTTPException(404, "Store not found")

    cfg = store.payment_config or {}
    masked = {}
    for provider, data in cfg.items():
        masked[provider] = {
            k: ("****" + str(v)[-4:] if k in ("api_key", "secret_key") and v else v)
            for k, v in data.items()
        }
    return {"providers": masked, "configured": list(cfg.keys())}


@router.post("/payments")
async def set_payment_config(
    body: PaymentProviderConfig,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Add or update a payment provider config. Keys are Fernet-encrypted before storage."""
    _require_admin()  # C4 FIX
    store_id = current_tenant_id.get()
    if not store_id:
        raise HTTPException(401, "No tenant context")

    result = await db.execute(select(Store).where(Store.id == store_id))
    store = result.scalar_one_or_none()
    if not store:
        raise HTTPException(404, "Store not found")

    cfg = store.payment_config or {}

    # Encrypt sensitive keys with 'enc_' prefix convention
    provider_data: dict = {"sandbox": body.sandbox, "enabled": body.enabled}
    if body.api_key:
        provider_data["api_key"] = "enc_" + app_settings.encrypt(body.api_key)
    if body.secret_key:
        provider_data["secret_key"] = "enc_" + app_settings.encrypt(body.secret_key)

    cfg[body.provider] = provider_data
    store.payment_config = cfg

    await _audit(db, store_id, _current_user_id.get(), "payment.configure", "payment", body.provider,
                 {"provider": body.provider, "sandbox": body.sandbox}, request)
    await db.commit()
    return {"provider": body.provider, "status": "configured", "sandbox": body.sandbox}


@router.delete("/payments/{provider}")
async def remove_payment_config(
    provider: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    _require_admin()  # C4 FIX
    store_id = current_tenant_id.get()
    if not store_id:
        raise HTTPException(401, "No tenant context")
    result = await db.execute(select(Store).where(Store.id == store_id))
    store = result.scalar_one_or_none()
    if not store:
        raise HTTPException(404, "Store not found")

    cfg = store.payment_config or {}
    if provider not in cfg:
        raise HTTPException(404, f"Provider '{provider}' not configured")
    del cfg[provider]
    store.payment_config = cfg
    await _audit(db, store_id, _current_user_id.get(), "payment.remove", "payment", provider, {}, request)
    await db.commit()
    return {"provider": provider, "status": "removed"}


# ─── Users / team management ──────────────────────────────────────────────────
@router.get("/users")
async def list_users(db: AsyncSession = Depends(get_db)):
    store_id = current_tenant_id.get()
    if not store_id:
        raise HTTPException(401, "No tenant context")
    result = await db.execute(
        select(User).where(User.store_id == store_id, User.is_active == True)
    )
    users = result.scalars().all()
    return [_serialize_user(u) for u in users]


@router.post("/users", status_code=201)
async def invite_user(
    body: InviteUserRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    store_id = current_tenant_id.get()
    role = current_user_role.get()
    if role != "admin":
        raise HTTPException(403, "Only admins can invite users")

    existing = await db.execute(select(User).where(User.email == body.email))
    if existing.scalar_one_or_none():
        raise HTTPException(409, "Email already registered")

    if body.role not in ("admin", "viewer"):
        raise HTTPException(400, "Role must be 'admin' or 'viewer'")

    user = User(
        store_id=store_id,
        email=body.email,
        hashed_password=hash_password(body.password),
        role=body.role,
    )
    db.add(user)
    await db.flush()
    await _audit(db, store_id, _current_user_id.get(), "user.invite", "user", str(user.id),
                 {"email": body.email, "role": body.role}, request)
    await db.commit()
    return _serialize_user(user)


@router.patch("/users/{user_id}/role")
async def update_user_role(
    user_id: int,
    body: UpdateUserRoleRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    store_id = current_tenant_id.get()
    role = current_user_role.get()
    if role != "admin":
        raise HTTPException(403, "Only admins can change roles")

    result = await db.execute(
        select(User).where(User.id == user_id, User.store_id == store_id)
    )
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(404, "User not found")
    if body.role not in ("admin", "viewer"):
        raise HTTPException(400, "Role must be 'admin' or 'viewer'")

    user.role = body.role
    await _audit(db, store_id, _current_user_id.get(), "user.role_change", "user", str(user_id),
                 {"new_role": body.role}, request)
    await db.commit()
    return _serialize_user(user)


@router.delete("/users/{user_id}", status_code=204)
async def revoke_user(
    user_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    store_id = current_tenant_id.get()
    role = current_user_role.get()
    if role != "admin":
        raise HTTPException(403, "Only admins can revoke access")

    result = await db.execute(
        select(User).where(User.id == user_id, User.store_id == store_id)
    )
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(404, "User not found")

    user.is_active = False
    await _audit(db, store_id, _current_user_id.get(), "user.revoke", "user", str(user_id), {}, request)
    await db.commit()


# ─── WhatsApp credentials (per-store) ────────────────────────────────────────
@router.post("/whatsapp-credentials")
async def set_whatsapp_credentials(
    body: "WhatsAppCredentialsUpdate",
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """
    E23 FIX: Store per-store WhatsApp credentials (encrypted).
    Each store gets its own Meta App token + phone_number_id.
    Revoking one store's token has zero impact on other stores.
    """
    _require_admin()
    store_id = current_tenant_id.get()
    if not store_id:
        raise HTTPException(401, "No tenant context")

    result = await db.execute(select(Store).where(Store.id == store_id))
    store = result.scalar_one_or_none()
    if not store:
        raise HTTPException(404, "Store not found")

    # Encrypt and persist
    store.whatsapp_access_token_enc = app_settings.encrypt(body.access_token)
    store.whatsapp_phone_number_id = body.phone_number_id

    await _audit(db, store_id, _current_user_id.get(), "whatsapp.credentials_update", "store", str(store_id),
                 {"phone_number_id": body.phone_number_id}, request)
    await db.commit()
    return {
        "status": "configured",
        "phone_number_id": body.phone_number_id,
        "token_stored": True,
    }


@router.delete("/whatsapp-credentials")
async def remove_whatsapp_credentials(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Remove per-store WA credentials — falls back to global settings."""
    _require_admin()
    store_id = current_tenant_id.get()
    if not store_id:
        raise HTTPException(401, "No tenant context")

    result = await db.execute(select(Store).where(Store.id == store_id))
    store = result.scalar_one_or_none()
    if not store:
        raise HTTPException(404, "Store not found")

    store.whatsapp_access_token_enc = None
    store.whatsapp_phone_number_id = None
    await _audit(db, store_id, _current_user_id.get(), "whatsapp.credentials_remove", "store", str(store_id), {}, request)
    await db.commit()
    return {"status": "removed", "fallback": "global_settings"}


# ─── Audit log viewer ─────────────────────────────────────────────────────────
@router.get("/audit-log")
async def get_audit_log(
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
):
    store_id = current_tenant_id.get()
    if not store_id:
        raise HTTPException(401, "No tenant context")
    result = await db.execute(
        select(AuditLog)
        .where(AuditLog.store_id == store_id)
        .order_by(AuditLog.created_at.desc())
        .limit(limit)
    )
    logs = result.scalars().all()
    return [
        {
            "id": log.id,
            "action": log.action,
            "resource_type": log.resource_type,
            "resource_id": log.resource_id,
            "detail": log.detail,
            "ip_address": log.ip_address,
            "created_at": log.created_at.isoformat() if log.created_at else None,
        }
        for log in logs
    ]


# ─── Serializers ──────────────────────────────────────────────────────────────
def _serialize_store(s: Store) -> dict:
    return {
        "id": s.id,
        "name": s.name,
        "slug": s.slug,
        "language": s.language,
        "timezone": getattr(s, "timezone", "Africa/Tunis"),
        "logo_url": getattr(s, "logo_url", None),
        "support_email": getattr(s, "support_email", None),
        "ai_agent_prompt": s.ai_agent_prompt,
        "order_confirmation_msg": getattr(s, "order_confirmation_msg", None),
        "post_payment_msg": getattr(s, "post_payment_msg", None),
        "conversation_timeout_min": getattr(s, "conversation_timeout_min", 30),
        "stock_api_url": s.stock_api_url,
        "whatsapp_phone": s.whatsapp_phone,
        # E23: indicate whether per-store WA credentials are configured (never expose token)
        "whatsapp_configured": bool(getattr(s, "whatsapp_access_token_enc", None)),
        "whatsapp_phone_number_id": getattr(s, "whatsapp_phone_number_id", None),
        "is_active": s.is_active,
        "created_at": s.created_at.isoformat() if s.created_at else None,
    }


def _serialize_user(u: User) -> dict:
    return {
        "id": u.id,
        "email": u.email,
        "role": u.role,
        "is_active": u.is_active,
        "created_at": u.created_at.isoformat() if u.created_at else None,
    }
