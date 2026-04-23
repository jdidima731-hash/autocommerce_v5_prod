"""tests/unit/test_ai_agent.py — FSM state machine logic tests"""

import json
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime, timezone, timedelta


class TestFSMTimeout:

    def test_no_timeout_when_recent(self):
        from services.ai_agent import _check_timeout
        customer = MagicMock()
        customer.last_message_at = datetime.now(timezone.utc) - timedelta(minutes=5)
        assert _check_timeout(customer, timeout_min=30) is False

    def test_timeout_when_stale(self):
        from services.ai_agent import _check_timeout
        customer = MagicMock()
        customer.last_message_at = datetime.now(timezone.utc) - timedelta(minutes=45)
        assert _check_timeout(customer, timeout_min=30) is True

    def test_no_timeout_when_no_last_message(self):
        from services.ai_agent import _check_timeout
        customer = MagicMock()
        customer.last_message_at = None
        assert _check_timeout(customer, timeout_min=30) is False

    def test_exact_boundary_not_timed_out(self):
        from services.ai_agent import _check_timeout
        customer = MagicMock()
        customer.last_message_at = datetime.now(timezone.utc) - timedelta(minutes=29)
        assert _check_timeout(customer, timeout_min=30) is False


class TestDeliveryExtraction:

    @pytest.mark.asyncio
    async def test_extract_complete_delivery(self, mock_openai):
        from services.ai_agent import _extract_delivery_info
        mock_openai.chat.completions.create.return_value.choices[0].message.content = json.dumps({
            "name": "Ahmed Ben Ali",
            "address": "12 Rue de la République, Tunis",
            "payment_method": "cash",
            "complete": True,
            "missing": [],
        })
        result = await _extract_delivery_info("Ahmed Ben Ali, 12 rue République Tunis, cash")
        assert result["complete"] is True
        assert result["name"] == "Ahmed Ben Ali"

    @pytest.mark.asyncio
    async def test_extract_incomplete_delivery(self, mock_openai):
        from services.ai_agent import _extract_delivery_info
        mock_openai.chat.completions.create.return_value.choices[0].message.content = json.dumps({
            "name": "Ahmed",
            "address": None,
            "payment_method": None,
            "complete": False,
            "missing": ["adresse"],
        })
        result = await _extract_delivery_info("Je m'appelle Ahmed")
        assert result["complete"] is False
        assert "adresse" in result["missing"]

    @pytest.mark.asyncio
    async def test_extract_delivery_fallback_on_error(self, mock_openai):
        from services.ai_agent import _extract_delivery_info
        mock_openai.chat.completions.create.side_effect = Exception("OpenAI down")
        result = await _extract_delivery_info("some text")
        assert result["complete"] is False
        assert len(result["missing"]) > 0


class TestProviderNormalization:

    @pytest.mark.asyncio
    async def test_payment_provider_mapping(self, mock_openai):
        """Test that various spellings of payment methods are normalized correctly."""
        from services.ai_agent import _create_order_from_state
        from unittest.mock import AsyncMock, MagicMock

        db = AsyncMock()
        db.add = MagicMock()
        db.flush = AsyncMock()

        store = MagicMock(id=1)
        customer = MagicMock(
            id=1,
            conversation_state={
                "last_product": {"product_id": 1, "name": "Test", "price": 10.0},
                "quantity": 1,
            }
        )

        # Test "espèces" → "cash"
        delivery = {"name": "Ali", "address": "Tunis", "payment_method": "espèces", "complete": True}
        order = await _create_order_from_state(db, store, customer, delivery)
        assert order is not None
        assert order.payment_provider == "cash"

    @pytest.mark.asyncio
    async def test_order_total_calculation(self, mock_openai):
        from services.ai_agent import _create_order_from_state
        from unittest.mock import AsyncMock, MagicMock

        db = AsyncMock()
        db.add = MagicMock()
        db.flush = AsyncMock()

        store = MagicMock(id=1)
        customer = MagicMock(
            id=1,
            conversation_state={
                "last_product": {"product_id": 5, "name": "Chaussure", "price": 89.900},
                "quantity": 2,
            }
        )
        delivery = {"name": "Fatma", "address": "Sfax", "payment_method": "flouci", "complete": True}
        order = await _create_order_from_state(db, store, customer, delivery)
        assert order is not None
        assert order.total_amount == pytest.approx(179.800, abs=0.001)
        assert order.items[0]["qty"] == 2


class TestSystemPrompt:

    def test_prompt_includes_store_name(self):
        from services.ai_agent import build_system_prompt
        store = MagicMock(name="Ma Boutique", language="fr", ai_agent_prompt=None)
        customer = MagicMock(language="fr", conversation_state={})
        prompt = build_system_prompt(store, customer)
        assert "Ma Boutique" in prompt

    def test_prompt_arabic_language(self):
        from services.ai_agent import build_system_prompt
        store = MagicMock(name="متجري", language="ar", ai_agent_prompt=None)
        customer = MagicMock(language="ar", conversation_state={})
        prompt = build_system_prompt(store, customer)
        assert "العربية" in prompt

    def test_prompt_includes_custom_instructions(self):
        from services.ai_agent import build_system_prompt
        store = MagicMock(name="Shop", language="fr", ai_agent_prompt="Toujours offrir la livraison gratuite.")
        customer = MagicMock(language="fr", conversation_state={})
        prompt = build_system_prompt(store, customer)
        assert "Toujours offrir la livraison gratuite." in prompt
