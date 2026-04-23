"""
whatsapp_client.py — WhatsApp Cloud API client
E23 FIX: per-store credentials — each store has its own WA token + phone_number_id.
Falls back to global settings if store has no dedicated config.
"""

import logging
from typing import Any

import httpx

from config import settings

logger = logging.getLogger(__name__)

WA_API_BASE = "https://graph.facebook.com/v19.0"


class WhatsAppClient:
    def __init__(self, store=None):
        """
        E23 FIX: resolve credentials per-store.
        Priority: store.whatsapp_access_token_enc > global settings.WHATSAPP_ACCESS_TOKEN
        This means each store uses its own Meta App credentials — one store's token
        being revoked does not affect any other store.
        """
        # Decrypt per-store token if configured
        token = None
        phone_id = None

        if store is not None:
            # Per-store encrypted token
            enc_token = getattr(store, "whatsapp_access_token_enc", None)
            if enc_token:
                try:
                    token = settings.decrypt(enc_token)
                except Exception as e:
                    logger.warning(f"Failed to decrypt WA token for store {store.id}: {e} — using global token")

            # Per-store phone_number_id
            phone_id = getattr(store, "whatsapp_phone_number_id", None)

        # Fallback to global credentials
        self.access_token = token or settings.WHATSAPP_ACCESS_TOKEN
        self.phone_number_id = phone_id or settings.WHATSAPP_PHONE_NUMBER_ID

        self.headers = {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json",
        }

    async def send_text(self, to: str, text: str) -> dict[str, Any]:
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": to,
            "type": "text",
            "text": {"preview_url": False, "body": text},
        }
        return await self._post(payload)

    async def send_interactive_buttons(
        self, to: str, body: str, buttons: list[dict]
    ) -> dict[str, Any]:
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": to,
            "type": "interactive",
            "interactive": {
                "type": "button",
                "body": {"text": body},
                "action": {
                    "buttons": [
                        {"type": "reply", "reply": {"id": b["id"], "title": b["title"][:20]}}
                        for b in buttons[:3]
                    ]
                },
            },
        }
        return await self._post(payload)

    async def send_product_card(
        self, to: str, product_name: str, price: float, stock: int, image_url: str | None = None
    ) -> dict[str, Any]:
        body = f"🛍️ *{product_name}*\n💰 Prix: {price:.3f} TND\n📦 Stock: {stock} unité(s)"
        buttons = [
            {"id": "confirm_order", "title": "✅ Commander"},
            {"id": "see_alternatives", "title": "🔄 Alternatives"},
            {"id": "cancel", "title": "❌ Annuler"},
        ]
        return await self.send_interactive_buttons(to, body, buttons)

    async def mark_as_read(self, message_id: str) -> dict[str, Any]:
        payload = {
            "messaging_product": "whatsapp",
            "status": "read",
            "message_id": message_id,
        }
        return await self._post(payload)

    async def _post(self, payload: dict) -> dict[str, Any]:
        url = f"{WA_API_BASE}/{self.phone_number_id}/messages"
        async with httpx.AsyncClient(timeout=15.0) as http:
            try:
                r = await http.post(url, json=payload, headers=self.headers)
                r.raise_for_status()
                return r.json()
            except httpx.HTTPStatusError as e:
                logger.error(f"WhatsApp API error {e.response.status_code}: {e.response.text}")
                raise
            except Exception as e:
                logger.error(f"WhatsApp send failed: {e}")
                raise
