"""api/v1/whatsapp.py — WhatsApp Cloud API webhook (P0 fixed)

Fixes applied:
  - P0-4: store_id resolved from phone_number_id via DB lookup (no more hardcoded 1)
  - P0-6: interactive button_reply and list_reply dispatched to task
  - Graceful fallback if phone_number_id unknown (log + 200, never 4xx to Meta)
"""

import hashlib
import hmac
import json
import logging

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from models.database import get_db, StorePhoneMapping
from services.tasks import process_whatsapp_message
from middleware.tenant import current_tenant_id

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/whatsapp", tags=["WhatsApp"])


# ─── Webhook verification (GET) ───────────────────────────────────────────────
@router.get("/webhook")
async def verify_webhook(
    hub_mode: str | None = None,
    hub_challenge: str | None = None,
    hub_verify_token: str | None = None,
):
    if hub_mode == "subscribe" and hub_verify_token == settings.WHATSAPP_VERIFY_TOKEN:
        logger.info("WhatsApp webhook verified successfully")
        return int(hub_challenge)
    raise HTTPException(status_code=403, detail="Webhook verification failed")


# ─── Incoming messages (POST) ─────────────────────────────────────────────────
@router.post("/webhook")
async def receive_webhook(
    request: Request,
    bg: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    body = await request.body()

    # Signature verification
    sig_header = request.headers.get("X-Hub-Signature-256", "")
    if not sig_header.startswith("sha256="):
        raise HTTPException(status_code=401, detail="Missing X-Hub-Signature-256")

    expected = hmac.new(
        settings.WHATSAPP_APP_SECRET.encode(), body, hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(sig_header.removeprefix("sha256="), expected):
        raise HTTPException(status_code=401, detail="Invalid webhook signature")

    data = json.loads(body)

    for entry in data.get("entry", []):
        for change in entry.get("changes", []):
            if change.get("field") != "messages":
                continue

            val = change["value"]
            phone_number_id = val.get("metadata", {}).get("phone_number_id")

            # P0-4: Resolve store_id from phone_number_id via DB
            store_id = await _resolve_store_id(db, phone_number_id)
            if store_id is None:
                logger.warning(
                    f"Unknown phone_number_id='{phone_number_id}'. "
                    f"Register via POST /api/v1/whatsapp/register-phone"
                )
                continue  # Never return 4xx to Meta

            for msg in val.get("messages", []):
                from_phone = msg.get("from")
                msg_id = msg.get("id")
                msg_type = msg.get("type")

                payload: dict = {
                    "from": from_phone,
                    "id": msg_id,
                    "type": msg_type,
                    "store_id": store_id,
                    "phone_number_id": phone_number_id,
                }

                if msg_type == "text":
                    payload["body"] = msg["text"]["body"]

                elif msg_type in ("image", "document", "sticker"):
                    media_data = msg.get(msg_type, {})
                    payload["media_id"] = media_data.get("id")
                    payload["mime_type"] = media_data.get("mime_type")

                elif msg_type == "audio":
                    payload["media_id"] = msg["audio"]["id"]

                elif msg_type == "interactive":
                    # P0-6: properly route button and list replies
                    interactive = msg.get("interactive", {})
                    itype = interactive.get("type")
                    if itype == "button_reply":
                        payload["type"] = "interactive"
                        payload["button_id"] = interactive["button_reply"]["id"]
                        payload["button_title"] = interactive["button_reply"].get("title", "")
                    elif itype == "list_reply":
                        payload["type"] = "interactive"
                        payload["button_id"] = interactive["list_reply"]["id"]
                        payload["button_title"] = interactive["list_reply"].get("title", "")
                    else:
                        logger.debug(f"Unknown interactive type: {itype}")
                        continue

                elif msg_type == "location":
                    loc = msg.get("location", {})
                    payload["latitude"] = loc.get("latitude")
                    payload["longitude"] = loc.get("longitude")

                else:
                    logger.debug(f"Unhandled WA message type: {msg_type}")
                    continue

                bg.add_task(process_whatsapp_message.delay, payload)

            for status in val.get("statuses", []):
                logger.debug(f"WA status: {status.get('status')} msg={status.get('id')}")

    return {"status": "received"}


async def _resolve_store_id(db: AsyncSession, phone_number_id: str | None) -> int | None:
    if not phone_number_id:
        return None
    result = await db.execute(
        select(StorePhoneMapping).where(
            StorePhoneMapping.phone_number_id == phone_number_id,
            StorePhoneMapping.is_active == True,
        )
    )
    mapping = result.scalar_one_or_none()
    return mapping.store_id if mapping else None


# ─── Phone registration endpoint ──────────────────────────────────────────────
class RegisterPhoneRequest(BaseModel):
    phone_number_id: str
    display_phone: str | None = None


@router.post("/register-phone", status_code=201)
async def register_phone(body: RegisterPhoneRequest, db: AsyncSession = Depends(get_db)):
    """Link a WhatsApp phone_number_id to the current store. Call once during onboarding."""
    store_id = current_tenant_id.get()
    if not store_id:
        raise HTTPException(status_code=401, detail="No tenant context")

    existing = await db.execute(
        select(StorePhoneMapping).where(StorePhoneMapping.phone_number_id == body.phone_number_id)
    )
    mapping = existing.scalar_one_or_none()

    if mapping:
        if mapping.store_id != store_id:
            raise HTTPException(status_code=409, detail="phone_number_id already registered to another store")
        mapping.display_phone = body.display_phone
        mapping.is_active = True
    else:
        mapping = StorePhoneMapping(
            phone_number_id=body.phone_number_id,
            store_id=store_id,
            display_phone=body.display_phone,
        )
        db.add(mapping)

    await db.commit()
    return {
        "phone_number_id": mapping.phone_number_id,
        "store_id": mapping.store_id,
        "display_phone": mapping.display_phone,
        "status": "registered",
    }


@router.get("/registered-phones")
async def list_registered_phones(db: AsyncSession = Depends(get_db)):
    store_id = current_tenant_id.get()
    if not store_id:
        raise HTTPException(status_code=401, detail="No tenant context")
    result = await db.execute(
        select(StorePhoneMapping).where(
            StorePhoneMapping.store_id == store_id,
            StorePhoneMapping.is_active == True,
        )
    )
    return [
        {"phone_number_id": m.phone_number_id, "display_phone": m.display_phone}
        for m in result.scalars().all()
    ]
