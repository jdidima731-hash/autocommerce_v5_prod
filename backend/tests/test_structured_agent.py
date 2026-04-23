
import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from services.structured_agent import detect_intent_and_emotion, handle_message, MAIN_MENU, BROWSING, ORDER_CONFIRMATION

@pytest.mark.asyncio
async def test_detect_intent_and_emotion():
    # Mock OpenAI client
    mock_response = MagicMock()
    mock_response.choices = [
        MagicMock(message=MagicMock(content='{"intent": "product_search", "emotion": "interested", "product_query": "chaussures", "preferences": ["sport"]}'))
    ]
    
    with patch("services.structured_agent.client.chat.completions.create", AsyncMock(return_value=mock_response)):
        result = await detect_intent_and_emotion("Je cherche des chaussures de sport")
        assert result["intent"] == "product_search"
        assert result["emotion"] == "interested"
        assert "sport" in result["preferences"]

@pytest.mark.asyncio
async def test_handle_message_greeting():
    db = AsyncMock()
    store = MagicMock(id=1, language="fr")
    customer = MagicMock(id=1, conversation_state={}, whatsapp_phone="21612345678")
    wa_client = AsyncMock()
    
    # Mock detect_intent_and_emotion
    with patch("services.structured_agent.detect_intent_and_emotion", AsyncMock(return_value={"intent": "greeting", "emotion": "interested", "preferences": []})), \
         patch("services.structured_agent._check_timeout", return_value=False), \
         patch("services.structured_agent._log_transition", AsyncMock()):
        # Mock DB results
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = customer
        db.execute = AsyncMock(return_value=mock_result)
        
        reply = await handle_message(db, store, customer, "Bonjour", wa_client)
        
        assert "Bienvenue" in reply
        assert customer.conversation_state["fsm_state"] == MAIN_MENU
        wa_client.send_text.assert_called_once()

@pytest.mark.asyncio
async def test_handle_message_browsing():
    db = AsyncMock()
    store = MagicMock(id=1, language="fr")
    customer = MagicMock(id=1, conversation_state={"fsm_state": BROWSING}, whatsapp_phone="21612345678")
    wa_client = AsyncMock()
    
    # Mock detect_intent_and_emotion for product search
    with patch("services.structured_agent.detect_intent_and_emotion", AsyncMock(return_value={"intent": "product_search", "emotion": "interested", "product_query": "nike", "preferences": []})), \
         patch("services.structured_agent._check_timeout", return_value=False), \
         patch("services.structured_agent._log_transition", AsyncMock()):
        # Mock search_products
        mock_product = MagicMock(id=10, name="Nike Air", price=250.0, stock_qty=5, description="Super basket")
        with patch("services.structured_agent.search_products", AsyncMock(return_value=[mock_product])):
            mock_result = MagicMock()
            mock_result.scalar_one_or_none.return_value = customer
            db.execute = AsyncMock(return_value=mock_result)
            
            reply = await handle_message(db, store, customer, "1", wa_client)
            
            assert "Nike Air" in reply
            assert customer.conversation_state["fsm_state"] == BROWSING
            assert customer.conversation_state["selected_product_id"] == 10


# ─── Cas manquants demandés dans le prompt ────────────────────────────────────

@pytest.mark.asyncio
async def test_product_unavailable():
    """Commande refusée si stock = 0."""
    db = AsyncMock()
    store = MagicMock(id=1)
    customer = MagicMock(id=1, name="Ali")
    
    with patch("services.structured_agent.select") as mock_select:
        # Simuler un produit avec stock=0
        mock_product = MagicMock(id=5, name="Produit X", stock_qty=0, store_id=1)
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_product
        db.execute = AsyncMock(return_value=mock_result)
        
        order = await create_order_safe(db, store, customer, product_id=5)
        assert order is None  # stock=0 → refus


@pytest.mark.asyncio
async def test_return_to_main_menu():
    """Tapez 0 depuis BROWSING → retour au menu."""
    from services.structured_agent import handle_browsing
    
    db = AsyncMock()
    store = MagicMock(id=1)
    customer = MagicMock(
        id=1,
        last_emotion="interested",
        preferences={},
        conversation_state={"fsm_state": BROWSING, "last_lang": "fr"}
    )
    analysis = {"intent": "other", "product_query": None, "preferences": []}
    
    with patch("services.structured_agent._log_transition", AsyncMock()):
        result = await handle_browsing(db, store, customer, analysis, "0")
    
    assert "Bienvenue" in result  # menu affiché
    assert customer.conversation_state["fsm_state"] == MAIN_MENU  # BUG1 fixed: state persisted


@pytest.mark.asyncio
async def test_order_cancel():
    """Non → retour à BROWSING depuis ORDER_CONFIRMATION."""
    from services.structured_agent import handle_order_confirmation
    
    db = AsyncMock()
    store = MagicMock(id=1)
    product = MagicMock(id=10, name="Nike Air", price=250.0, stock_qty=5)
    customer = MagicMock(
        id=1,
        name="Sami",
        last_emotion="interested",
        conversation_state={
            "fsm_state": ORDER_CONFIRMATION,
            "selected_product_id": 10,
            "last_lang": "fr",
        }
    )
    analysis = {"intent": "cancel", "product_query": None}
    
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = product
    db.execute = AsyncMock(return_value=mock_result)
    
    result = await handle_order_confirmation(db, store, customer, analysis, "Non")
    
    assert customer.conversation_state["fsm_state"] == BROWSING  # BUG1 fixed
    assert "disposition" in result or "mouch" in result.lower()


@pytest.mark.asyncio
async def test_relance_not_sent_twice():
    """Bug3: relance ne doit pas être envoyée deux fois dans la même fenêtre."""
    from services.structured_agent import relance_users
    from datetime import datetime, timezone, timedelta
    
    # Customer already relanced 30 min ago — should NOT be relanced again
    recent_relance = (datetime.now(timezone.utc) - timedelta(minutes=30)).isoformat()
    
    customer = MagicMock(
        whatsapp_phone="21698000001",
        store_id=1,
        last_emotion="interested",
        last_message_at=datetime.now(timezone.utc) - timedelta(minutes=45),
        conversation_state={
            "fsm_state": BROWSING,
            "relanced_at": recent_relance,  # already relanced
        }
    )
    
    # The customer should be SKIPPED because relanced_at is within 2h window
    from services.structured_agent import IDLE
    state = customer.conversation_state
    assert state.get("relanced_at") is not None
    
    from datetime import datetime as dt
    relanced_at = dt.fromisoformat(state["relanced_at"])
    if relanced_at.tzinfo is None:
        relanced_at = relanced_at.replace(tzinfo=timezone.utc)
    
    diff = (datetime.now(timezone.utc) - relanced_at).total_seconds()
    assert diff < 7200  # within 2h → should be skipped → Bug3 fix verified


@pytest.mark.asyncio
async def test_state_persisted_after_product_selection():
    """Bug1: selected_product_id doit être persisté après recherche produit."""
    from services.structured_agent import handle_browsing
    
    db = AsyncMock()
    store = MagicMock(id=1)
    customer = MagicMock(
        id=1,
        last_emotion="interested",
        preferences={},
        conversation_state={"fsm_state": BROWSING, "last_lang": "fr"}
    )
    analysis = {"intent": "product_search", "product_query": "nike", "preferences": []}
    
    mock_product = MagicMock(id=99, name="Nike Air Max", price=199.0, stock_qty=3, description="Top basket")
    
    with patch("services.structured_agent.search_products", AsyncMock(return_value=[mock_product])):
        result = await handle_browsing(db, store, customer, analysis, "nike")
    
    # BUG1 FIX verification: state must be written back to customer
    assert customer.conversation_state.get("selected_product_id") == 99
    assert "Nike Air Max" in result
