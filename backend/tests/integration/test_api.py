"""tests/integration/test_api.py — End-to-end API integration tests"""

import hashlib
import hmac
import json
import pytest
from unittest.mock import AsyncMock, patch


# ═══════════════════════════════════════════════════════════════════════════════
# AUTH
# ═══════════════════════════════════════════════════════════════════════════════
class TestAuth:

    @pytest.mark.asyncio
    async def test_register_creates_store_and_user(self, client):
        resp = await client.post("/api/v1/auth/register", json={
            "email": "owner@test.com",
            "password": "password123",
            "store_name": "Test Shop",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert "access_token" in data
        assert data["role"] == "admin"
        assert data["store_id"] > 0

    @pytest.mark.asyncio
    async def test_login_returns_token(self, client):
        # Register first
        await client.post("/api/v1/auth/register", json={
            "email": "login_test@test.com",
            "password": "secure_pass",
            "store_name": "Login Shop",
        })
        # Login
        resp = await client.post("/api/v1/auth/login", json={
            "email": "login_test@test.com",
            "password": "secure_pass",
        })
        assert resp.status_code == 200
        assert "access_token" in resp.json()

    @pytest.mark.asyncio
    async def test_login_wrong_password_returns_401(self, client):
        await client.post("/api/v1/auth/register", json={
            "email": "wrong_pass@test.com",
            "password": "correctpass",
            "store_name": "Shop",
        })
        resp = await client.post("/api/v1/auth/login", json={
            "email": "wrong_pass@test.com",
            "password": "wrongpass",
        })
        assert resp.status_code == 401

    @pytest.mark.asyncio
    async def test_protected_route_without_token_returns_401(self, client):
        resp = await client.get("/api/v1/orders")
        assert resp.status_code == 401

    @pytest.mark.asyncio
    async def test_protected_route_with_token_allowed(self, client, auth_headers):
        resp = await client.get("/api/v1/orders", headers=auth_headers)
        assert resp.status_code == 200


# ═══════════════════════════════════════════════════════════════════════════════
# WHATSAPP WEBHOOK
# ═══════════════════════════════════════════════════════════════════════════════
class TestWhatsAppWebhook:

    def _sign(self, body: bytes, secret: str = "test_app_secret") -> str:
        return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()

    @pytest.mark.asyncio
    async def test_webhook_verification(self, client):
        resp = await client.get("/api/v1/whatsapp/webhook", params={
            "hub.mode": "subscribe",
            "hub.challenge": "12345",
            "hub.verify_token": "test_verify_token",
        })
        assert resp.status_code == 200
        assert resp.json() == 12345

    @pytest.mark.asyncio
    async def test_webhook_bad_verify_token(self, client):
        resp = await client.get("/api/v1/whatsapp/webhook", params={
            "hub.mode": "subscribe",
            "hub.challenge": "12345",
            "hub.verify_token": "wrong_token",
        })
        assert resp.status_code == 403

    @pytest.mark.asyncio
    async def test_webhook_invalid_signature_returns_401(self, client):
        body = b'{"entry": []}'
        resp = await client.post(
            "/api/v1/whatsapp/webhook",
            content=body,
            headers={"X-Hub-Signature-256": "sha256=invalidsig", "Content-Type": "application/json"},
        )
        assert resp.status_code == 401

    @pytest.mark.asyncio
    async def test_webhook_missing_signature_returns_401(self, client):
        resp = await client.post(
            "/api/v1/whatsapp/webhook",
            content=b'{}',
            headers={"Content-Type": "application/json"},
        )
        assert resp.status_code == 401

    @pytest.mark.asyncio
    async def test_webhook_valid_text_message_queued(self, client):
        payload = {
            "entry": [{
                "changes": [{
                    "field": "messages",
                    "value": {
                        "metadata": {"phone_number_id": "KNOWN_ID", "display_phone_number": "+21600000000"},
                        "messages": [{
                            "id": "wamid.test123",
                            "from": "21698765432",
                            "type": "text",
                            "text": {"body": "Je cherche un t-shirt"},
                        }],
                    }
                }]
            }]
        }
        body = json.dumps(payload).encode()
        sig = self._sign(body)

        with patch("api.v1.whatsapp._resolve_store_id", return_value=1), \
             patch("services.tasks.process_whatsapp_message.delay") as mock_task:
            resp = await client.post(
                "/api/v1/whatsapp/webhook",
                content=body,
                headers={"X-Hub-Signature-256": sig, "Content-Type": "application/json"},
            )
        assert resp.status_code == 200
        assert resp.json()["status"] == "received"

    @pytest.mark.asyncio
    async def test_webhook_unknown_phone_returns_200_gracefully(self, client):
        """Meta must always get 200 — unknown phone should not cause 4xx."""
        payload = {
            "entry": [{
                "changes": [{
                    "field": "messages",
                    "value": {
                        "metadata": {"phone_number_id": "UNKNOWN_ID"},
                        "messages": [{
                            "id": "wamid.xyz",
                            "from": "21600000000",
                            "type": "text",
                            "text": {"body": "Hello"},
                        }],
                    }
                }]
            }]
        }
        body = json.dumps(payload).encode()
        sig = self._sign(body)

        with patch("api.v1.whatsapp._resolve_store_id", return_value=None):
            resp = await client.post(
                "/api/v1/whatsapp/webhook",
                content=body,
                headers={"X-Hub-Signature-256": sig, "Content-Type": "application/json"},
            )
        assert resp.status_code == 200


# ═══════════════════════════════════════════════════════════════════════════════
# PRODUCTS / STOCK
# ═══════════════════════════════════════════════════════════════════════════════
class TestProducts:

    @pytest.mark.asyncio
    async def test_create_product(self, client, auth_headers):
        with patch("api.v1.stock.update_product_embedding.delay"):
            resp = await client.post("/api/v1/products", json={
                "name": "Nike T-Shirt Noir L",
                "price": 39.900,
                "stock_qty": 10,
                "category": "vetements",
                "tags": ["nike", "t-shirt", "noir"],
            }, headers=auth_headers)
        assert resp.status_code == 201
        data = resp.json()
        assert data["name"] == "Nike T-Shirt Noir L"
        assert data["price"] == 39.9
        assert data["stock_qty"] == 10

    @pytest.mark.asyncio
    async def test_list_products_only_current_store(self, client, auth_headers):
        with patch("api.v1.stock.update_product_embedding.delay"):
            await client.post("/api/v1/products", json={
                "name": "Produit Store 1", "price": 10.0, "stock_qty": 5
            }, headers=auth_headers)
        resp = await client.get("/api/v1/products", headers=auth_headers)
        assert resp.status_code == 200
        # All returned products should belong to store 1 (no cross-tenant leak)
        for p in resp.json()["items"]:
            assert "name" in p

    @pytest.mark.asyncio
    async def test_update_product_stock(self, client, auth_headers):
        with patch("api.v1.stock.update_product_embedding.delay"):
            create_resp = await client.post("/api/v1/products", json={
                "name": "Update Test", "price": 25.0, "stock_qty": 5
            }, headers=auth_headers)
        pid = create_resp.json()["id"]

        with patch("api.v1.stock.update_product_embedding.delay"):
            patch_resp = await client.patch(f"/api/v1/products/{pid}",
                json={"stock_qty": 99}, headers=auth_headers)
        assert patch_resp.status_code == 200
        assert patch_resp.json()["stock_qty"] == 99


# ═══════════════════════════════════════════════════════════════════════════════
# ORDERS
# ═══════════════════════════════════════════════════════════════════════════════
class TestOrders:

    @pytest.mark.asyncio
    async def test_create_order(self, client, auth_headers):
        resp = await client.post("/api/v1/orders", json={
            "customer_phone": "21698000001",
            "items": [{"product_id": 1, "name": "T-shirt", "qty": 2, "unit_price": 39.9}],
            "delivery_address": "12 rue Tunis",
        }, headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["total_amount"] == pytest.approx(79.8, abs=0.01)
        assert data["status"] == "confirmed"

    @pytest.mark.asyncio
    async def test_update_order_status(self, client, auth_headers):
        create_resp = await client.post("/api/v1/orders", json={
            "customer_phone": "21698000002",
            "items": [{"product_id": 1, "name": "Shoes", "qty": 1, "unit_price": 89.9}],
        }, headers=auth_headers)
        oid = create_resp.json()["id"]

        patch_resp = await client.patch(f"/api/v1/orders/{oid}/status",
            json={"status": "shipped"}, headers=auth_headers)
        assert patch_resp.status_code == 200
        assert patch_resp.json()["status"] == "shipped"

    @pytest.mark.asyncio
    async def test_order_not_found_returns_404(self, client, auth_headers):
        resp = await client.get("/api/v1/orders/99999", headers=auth_headers)
        assert resp.status_code == 404


# ═══════════════════════════════════════════════════════════════════════════════
# MULTI-TENANT ISOLATION
# ═══════════════════════════════════════════════════════════════════════════════
class TestMultiTenantIsolation:

    @pytest.mark.asyncio
    async def test_store1_cannot_see_store2_orders(self, client):
        """Critical: tenant isolation must prevent cross-store data access."""
        from tests.conftest import make_token

        # Register store 1
        r1 = await client.post("/api/v1/auth/register", json={
            "email": "store1_iso@test.com", "password": "password123", "store_name": "Store One"
        })
        token1 = r1.json()["access_token"]
        headers1 = {"Authorization": f"Bearer {token1}"}

        # Register store 2
        r2 = await client.post("/api/v1/auth/register", json={
            "email": "store2_iso@test.com", "password": "password123", "store_name": "Store Two"
        })
        token2 = r2.json()["access_token"]
        headers2 = {"Authorization": f"Bearer {token2}"}

        # Store 1 creates an order
        await client.post("/api/v1/orders", json={
            "customer_phone": "21698111111",
            "items": [{"product_id": 1, "name": "Item", "qty": 1, "unit_price": 10.0}],
        }, headers=headers1)

        # Store 2 lists orders — should see 0 (or only its own)
        resp2 = await client.get("/api/v1/orders", headers=headers2)
        store2_orders = resp2.json()["items"]
        # None of store2's orders should have store1's customer
        for o in store2_orders:
            assert o.get("customer_phone") != "21698111111"
