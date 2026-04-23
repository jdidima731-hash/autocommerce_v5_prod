"""
payment_factory.py — Multi-provider payment adapters
Providers: Flouci, Clix, TnPay, Cash on delivery
"""

import hashlib
import hmac
import json
import logging
from abc import ABC, abstractmethod
from typing import Any

import httpx

from config import settings

logger = logging.getLogger(__name__)


class BasePaymentAdapter(ABC):
    @abstractmethod
    async def create_intent(self, amount: float, order_id: str) -> dict[str, Any]:
        ...

    @abstractmethod
    async def verify_webhook(self, payload: bytes, signature: str) -> dict[str, Any]:
        ...


# ─── Flouci ───────────────────────────────────────────────────────────────────
class FlouciAdapter(BasePaymentAdapter):
    def __init__(self, cfg: dict):
        self.api_key = cfg["api_key"]
        self.secret_key = cfg["secret_key"]
        sandbox = cfg.get("sandbox", False)
        self.base = "https://sandbox.flouci.com/api" if sandbox else "https://api.flouci.com/api"

    async def create_intent(self, amount: float, order_id: str) -> dict:
        async with httpx.AsyncClient(timeout=15.0) as c:
            r = await c.post(
                f"{self.base}/payments/session",
                json={
                    "amount": round(amount, 3),
                    "order_id": order_id,
                    "success_url": f"{settings.SERVER_DOMAIN}/success",
                    "fail_url": f"{settings.SERVER_DOMAIN}/fail",
                    "webhook_url": f"{settings.SERVER_DOMAIN}/api/v1/payments/webhook/flouci",
                },
                headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
            )
            r.raise_for_status()
            d = r.json()["data"]
            return {"url": d["url"], "id": d["id"], "provider": "flouci"}

    async def verify_webhook(self, payload: bytes, signature: str) -> dict:
        expected = hmac.new(self.secret_key.encode(), payload, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature, expected):
            raise ValueError("Flouci: invalid webhook signature")
        return json.loads(payload)


# ─── Clix ─────────────────────────────────────────────────────────────────────
class ClixAdapter(BasePaymentAdapter):
    def __init__(self, cfg: dict):
        self.api_key = cfg["api_key"]
        sandbox = cfg.get("sandbox", False)
        self.base = "https://sandbox-api.clix.tn/v1" if sandbox else "https://api.clix.tn/v1"

    async def create_intent(self, amount: float, order_id: str) -> dict:
        async with httpx.AsyncClient(timeout=15.0) as c:
            r = await c.post(
                f"{self.base}/payment/initiate",
                json={
                    "amount": round(amount, 3),
                    "reference": order_id,
                    "callback_url": f"{settings.SERVER_DOMAIN}/api/v1/payments/webhook/clix",
                },
                headers={"X-API-Key": self.api_key},
            )
            r.raise_for_status()
            d = r.json()
            return {"url": d["payment_url"], "id": d["transaction_id"], "provider": "clix"}

    async def verify_webhook(self, payload: bytes, signature: str) -> dict:
        # Clix uses IP whitelist — no signature to verify
        return json.loads(payload)


# ─── TnPay ────────────────────────────────────────────────────────────────────
class TnPayAdapter(BasePaymentAdapter):
    def __init__(self, cfg: dict):
        self.api_key = cfg["api_key"]
        sandbox = cfg.get("sandbox", False)
        self.base = "https://sandbox.tnpay.tn/v2" if sandbox else "https://api.tnpay.tn/v2"

    async def create_intent(self, amount: float, order_id: str) -> dict:
        async with httpx.AsyncClient(timeout=15.0) as c:
            r = await c.post(
                f"{self.base}/checkout/create",
                json={
                    "amount": round(amount, 3),
                    "order_id": order_id,
                    "notify_url": f"{settings.SERVER_DOMAIN}/api/v1/payments/webhook/tnpay",
                },
                headers={"Authorization": f"Bearer {self.api_key}"},
            )
            r.raise_for_status()
            d = r.json()
            return {"url": d["checkout_url"], "id": d["transaction_id"], "provider": "tnpay"}

    async def verify_webhook(self, payload: bytes, signature: str) -> dict:
        return json.loads(payload)


# ─── Cash on Delivery ─────────────────────────────────────────────────────────
class CashAdapter(BasePaymentAdapter):
    def __init__(self, cfg: dict):
        # cfg is accepted but unused — COD requires no API keys
        self.sandbox = cfg.get("sandbox", False)

    async def create_intent(self, amount: float, order_id: str) -> dict:
        return {
            "url": None,
            "id": f"cash_{order_id}",
            "provider": "cash",
            "instructions": "Paiement à la livraison — règlement au livreur.",
        }

    async def verify_webhook(self, payload: bytes, signature: str) -> dict:
        # COD has no webhook — stub for interface compliance
        return json.loads(payload)


# ─── Factory ──────────────────────────────────────────────────────────────────
class PaymentFactory:
    _adapters = {
        "flouci": FlouciAdapter,
        "clix": ClixAdapter,
        "tnpay": TnPayAdapter,
        "cash": CashAdapter,
    }

    @staticmethod
    def get(provider: str, cfg: dict) -> BasePaymentAdapter:
        cls = PaymentFactory._adapters.get(provider.lower())
        if not cls:
            raise ValueError(f"Unsupported payment provider: '{provider}'. Available: {list(PaymentFactory._adapters)}")
        return cls(cfg)
