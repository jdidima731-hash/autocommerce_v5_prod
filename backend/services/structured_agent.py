"""
structured_agent.py — Agent IA WhatsApp structuré avec Pipeline Intention/Émotion
=============================================================================
Ce module implémente une approche hybride :
1. Détection d'intention et d'émotion via LLM.
2. Machine à états (FSM) pour le routage métier.
3. Handlers spécifiques pour chaque état.
4. Persistance des émotions et préférences client.
"""

import json
import logging
from datetime import datetime, timezone
from typing import List, Optional, Dict, Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from models.database import (
    Customer, Store, Product, Order, OrderStatus,
    ConversationLog, WhatsAppMessage,
)
from services.ai_agent import client, _log_transition, _check_timeout
from services.embedding_search import search_products as existing_search_products
from utils.whatsapp_client import WhatsAppClient

logger = logging.getLogger(__name__)

# ─── Constantes d'États ───────────────────────────────────────────────────────
MAIN_MENU = "main_menu"
BROWSING = "browsing"
ORDER_CONFIRMATION = "order_confirmation"
IDLE = "idle"

# ─── Émotions autorisées ──────────────────────────────────────────────────────
ALLOWED_EMOTIONS = ["interested", "hesitant", "frustrated", "urgent"]

# ─── Prompts ──────────────────────────────────────────────────────────────────
INTENT_EMOTION_PROMPT = f"""Analyse le message du client pour une boutique e-commerce. 
Le client peut s'exprimer en Français, Arabe classique ou en Darija Tunisienne (ex: 'nheb nechri', 'famma t-shirt k'hal?', 'fin woslet l'commande?').

Retourne UNIQUEMENT un JSON valide :
{{
  "intent": "product_search | order_status | talk_to_human | greeting | order_confirm | cancel | other",
  "emotion": "interested | hesitant | frustrated | urgent",
  "product_query": "terme de recherche ou null",
  "preferences": ["sport", "pas cher", etc] ou [],
  "detected_language": "fr | ar | darija"
}}

Règles :
- intent: 'product_search' si cherche un produit, 'order_status' si suit commande, 'talk_to_human' si veut un conseiller.
- emotion: Choisis parmi {ALLOWED_EMOTIONS}. Par défaut 'interested'.
- detected_language: Identifie la langue utilisée.
"""

# ─── 2️⃣ INTENT + EMOTION ──────────────────────────────────────────────────────

async def detect_intent_and_emotion(message: str) -> dict:
    """Détecte l'intention, l'émotion et les préférences du client."""
    try:
        r = await client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            max_tokens=150,
            messages=[
                {"role": "system", "content": INTENT_EMOTION_PROMPT},
                {"role": "user", "content": message},
            ],
        )
        raw = r.choices[0].message.content.strip().replace("```json", "").replace("```", "")
        data = json.loads(raw)
        
        # Validation émotion
        if data.get("emotion") not in ALLOWED_EMOTIONS:
            data["emotion"] = "interested"
            
        return data
    except Exception as e:
        logger.warning(f"Intent/Emotion detection failed: {e}")
        return {
            "intent": "other", 
            "emotion": "interested", 
            "product_query": None, 
            "preferences": []
        }

# ─── 4️⃣ MENU WHATSAPP ─────────────────────────────────────────────────────────

def send_main_menu(lang: str = "fr") -> str:
    """Retourne le texte du menu principal en fonction de la langue."""
    if lang == "darija":
        return (
            "👋 *Asslema bikom!*\n\n"
            "Chnouwa najem n'aawnek lyoum?\n"
            "1️⃣ *Chouf l'produitét mteena*\n"
            "2️⃣ *Tabba3 l'commande mteek*\n"
            "3️⃣ *Ahki maa conseiller*\n\n"
            "Ekhtar ra9m mel les choix elli louta."
        )
    return (
        "👋 *Bienvenue chez nous !*\n\n"
        "Comment puis-je vous aider aujourd'hui ?\n"
        "1️⃣ *Voir nos produits*\n"
        "2️⃣ *Suivre ma commande*\n"
        "3️⃣ *Parler à un conseiller*\n\n"
        "Tapez simplement le numéro de votre choix."
    )

# ─── 1️⃣ CORE HANDLER ──────────────────────────────────────────────────────────

async def handle_message(
    db: AsyncSession, 
    store: Store, 
    customer: Customer, 
    message: str,
    wa_client: WhatsAppClient
) -> str:
    """Point d'entrée principal pour le traitement des messages (Pipeline)."""
    
    # Verrouillage pour éviter les race conditions
    locked_result = await db.execute(
        select(Customer).where(Customer.id == customer.id).with_for_update()
    )
    customer = locked_result.scalar_one_or_none() or customer
    
    state = customer.conversation_state or {}
    current_fsm = state.get("fsm_state", IDLE)
    
    # Reset sur timeout
    timeout_min = getattr(store, "conversation_timeout_min", 30) or 30
    if _check_timeout(customer, timeout_min) and current_fsm != IDLE:
        await _log_transition(db, store.id, customer.id, current_fsm, IDLE, "timeout")
        state = {}
        current_fsm = IDLE

    # Analyse du message
    analysis = await detect_intent_and_emotion(message)
    intent = analysis.get("intent")
    emotion = analysis.get("emotion")
    
    # Mise à jour de la mémoire client (9️⃣)
    prefs = customer.preferences or {}
    for p in analysis.get("preferences", []):
        prefs[p] = prefs.get(p, 0) + 1
    
    customer.preferences = prefs
    customer.last_emotion = emotion
    state["last_emotion"] = emotion # Garder dans le state pour compatibilité handlers

    # Détection de la langue pour la réponse
    lang = analysis.get("detected_language", "fr")
    state["last_lang"] = lang

    # Premier message ou retour au menu
    if current_fsm == IDLE or intent == "greeting":
        reply = send_main_menu(lang)
        state["fsm_state"] = MAIN_MENU
        # Write back BEFORE log (state is our local dict for IDLE path)
        customer.conversation_state = state
        await _log_transition(db, store.id, customer.id, current_fsm, MAIN_MENU, "greeting")
    else:
        # Routage vers la State Machine (3️⃣)
        # BUG1 FIX: handlers modify customer.conversation_state directly via their
        # local `state = customer.conversation_state` reference.
        # After route() returns, we MUST read back from customer — NOT from our
        # stale local `state` variable which was captured before route() ran.
        reply = await route(db, store, customer, analysis, message, wa_client)
        # Reload state from customer (handlers wrote their changes here)
        state = customer.conversation_state or {}

    # Preserve emotion + lang on top of whatever handlers wrote
    state["last_emotion"] = emotion
    state["last_lang"] = lang

    # Sauvegarde de l'état
    customer.conversation_state = state
    customer.last_message_at = datetime.now(timezone.utc)
    db.add(customer)
    await db.commit()
    
    # Envoi de la réponse
    await wa_client.send_text(customer.whatsapp_phone, reply)
    return reply

# ─── 3️⃣ STATE MACHINE SIMPLE ──────────────────────────────────────────────────

async def route(
    db: AsyncSession,
    store: Store,
    customer: Customer,
    analysis: dict,
    message: str,
    wa_client: WhatsAppClient
) -> str:
    """Routeur basé sur l'état de la session."""
    state = customer.conversation_state or {}
    fsm = state.get("fsm_state", MAIN_MENU)
    
    try:
        if fsm == MAIN_MENU:
            return await handle_main_menu(db, store, customer, analysis, message)
        elif fsm == BROWSING:
            return await handle_browsing(db, store, customer, analysis, message)
        elif fsm == ORDER_CONFIRMATION:
            return await handle_order_confirmation(db, store, customer, analysis, message)
        else:
            return send_main_menu()
    except Exception as e:
        logger.error(f"Routing error: {e}")
        return "Désolé, j'ai rencontré une petite erreur. Comment puis-je vous aider ? (Tapez 0 pour le menu)"

# ─── 6️⃣ RECHERCHE ──────────────────────────────────────────────────────────────

async def search_products(db: AsyncSession, store_id: int, query: str) -> List[Product]:
    """Recherche de produits compatible avec l'existant."""
    try:
        results = await existing_search_products(db, store_id, {"keywords": [query]})
        if results:
            product_ids = [r["product_id"] for r in results[:3]]
            stmt = select(Product).where(Product.id.in_(product_ids))
            res = await db.execute(stmt)
            return list(res.scalars().all())
    except Exception as e:
        logger.warning(f"Advanced search failed, falling back to SQL: {e}")
    
    stmt = select(Product).where(
        Product.store_id == store_id,
        Product.is_active == True,
        Product.stock_qty > 0,
        Product.name.ilike(f"%{query}%")
    ).limit(3)
    res = await db.execute(stmt)
    return list(res.scalars().all())

# ─── 5️⃣ PRODUITS + FORMAT ─────────────────────────────────────────────────────

def format_product(product: Product) -> str:
    """Formate un produit pour WhatsApp (interface publique — M2 FIX: delegates to localized version)."""
    return format_product_localized(product, lang="fr")

# ─── HANDLERS DE NAVIGATION ──────────────────────────────────────────────────

async def handle_main_menu(db: AsyncSession, store: Store, customer: Customer, analysis: dict, message: str) -> str:
    """Gère les choix du menu principal."""
    state = customer.conversation_state  # mutable dict — changes here ARE visible to caller
    lang = state.get("last_lang", "fr")
    
    if "1" in message or "produit" in message.lower() or analysis["intent"] == "product_search":
        state["fsm_state"] = BROWSING
        customer.conversation_state = state  # BUG1 FIX: explicit write-back
        if lang == "darija":
            return "Chnouwa t'lawej lyoum? (ex: 't-shirt k'hal', 'sabbat sport')"
        return "Que recherchez-vous aujourd'hui ? (ex: 't-shirt noir', 'chaussures de sport')"
    
    elif "2" in message or "commande" in message.lower() or analysis["intent"] == "order_status":
        # No state change — stay in MAIN_MENU waiting for order number
        customer.conversation_state = state
        if lang == "darija":
            return "Bech ntabba3 l'commande mteek, aatini ra9m l'commande wala esmek l'kemel."
        return "Pour suivre votre commande, merci de me donner votre numéro de commande ou votre nom complet."
    
    elif "3" in message or "conseiller" in message.lower() or analysis["intent"] == "talk_to_human":
        customer.conversation_state = state
        if lang == "darija":
            return "Conseiller bech ykallemek aala WhatsApp f'a9rab wa9t. Nab9a maak ken t'heb tes'el haja okhra!"
        return "Un conseiller va vous contacter sur ce numéro WhatsApp sous peu. En attendant, je reste à votre disposition !"
    
    else:
        customer.conversation_state = state
        if lang == "darija":
            return "Ma f'hemtkech bel gda. Ekhtar *1*, *2* wala *3*.\n\n" + send_main_menu(lang)
        return "Je n'ai pas bien compris. Veuillez répondre par *1*, *2* ou *3*.\n\n" + send_main_menu(lang)

async def handle_browsing(db: AsyncSession, store: Store, customer: Customer, analysis: dict, message: str) -> str:
    """Gère la navigation et la recherche de produits."""
    state = customer.conversation_state
    lang = state.get("last_lang", "fr")
    
    if message.strip() == "0":
        state["fsm_state"] = MAIN_MENU
        customer.conversation_state = state  # BUG1 FIX
        return send_main_menu(lang)

    if message.strip() == "1" and state.get("selected_product_id"):
        # M1 FIX: set ORDER_CONFIRMATION BEFORE calling the sub-handler,
        # so the state is consistent if anything fails mid-handler.
        state["fsm_state"] = ORDER_CONFIRMATION
        customer.conversation_state = state  # BUG1 FIX: persist transition now
        return await handle_order_confirmation(db, store, customer, analysis, "INIT")

    if message.strip() == "2":
        # "Voir un autre produit" — clear selected and ask again
        state.pop("selected_product_id", None)
        customer.conversation_state = state
        if lang == "darija":
            return "D'accord ! Chnouwa t'heb tchouf ekher ?"
        return "D'accord ! Que cherchez-vous d'autre ?"

    query = analysis.get("product_query") or message

    # M3 FIX: enrich query with top customer preferences (most frequent first)
    # so the search reflects what this customer tends to buy.
    if customer.preferences:
        top_prefs = sorted(customer.preferences.items(), key=lambda x: x[1], reverse=True)
        pref_terms = [p for p, _ in top_prefs[:2]]  # top 2 preferences
        if pref_terms:
            enriched = f"{query} {' '.join(pref_terms)}"
            logger.debug(f"Query enriched with preferences: '{query}' → '{enriched}'")
            query = enriched

    products = await search_products(db, store.id, query)
    
    if not products:
        customer.conversation_state = state  # BUG1 FIX: no state change but write-back for consistency
        if customer.last_emotion == "frustrated":
            if lang == "darija":
                return "Samahni mal9itech elli t'lawej aalih. Najem n'aawnek b'haja okhra? Chnouwa t'heb bedhabt?"
            return "Je suis vraiment désolé de ne pas trouver ce que vous cherchez. Pouvez-vous essayer avec un autre mot-clé ? Je vais faire de mon mieux !"
        
        if lang == "darija":
            return "Désolé, mal9itech produitét hakka. Jarreb kelma okhra (ex: 'chemise', 'nike')!"
        return "Désolé, je n'ai pas trouvé de produits correspondant à votre recherche. Essayez un autre mot-clé (ex: 'chemise', 'nike') !"

    product = products[0]
    state["selected_product_id"] = product.id
    customer.conversation_state = state  # BUG1 FIX: persist selected_product_id
    
    prefix = ""
    if customer.last_emotion == "urgent":
        if lang == "darija":
            prefix = "🚀 *Fisa3 fisa3!* Chouf chnouwa 9aad lina fel stock:\n\n"
        else:
            prefix = "🚀 *On fait vite !* Voici ce qu'il nous reste en stock :\n\n"
    
    return prefix + format_product_localized(product, lang)

def format_product_localized(product: Product, lang: str = "fr") -> str:
    """Formate un produit avec les labels traduits."""
    desc = product.description[:100] + "..." if product.description and len(product.description) > 100 else (product.description or "")
    
    if lang == "darija":
        return (
            f"🔥 *{product.name}*\n"
            f"💰 *Soum : {product.price:.3f} TND*\n"
            f"📦 Stock : {product.stock_qty} disponible(s)\n"
            f"📝 {desc}\n\n"
            f"👉 Tapez *1* bech techri\n"
            f"👉 Tapez *2* bech tchouf haja okhra\n"
            f"👉 Tapez *0* bech tarjaa lel menu"
        )
    
    return (
        f"🔥 *{product.name}*\n"
        f"💰 *Prix : {product.price:.3f} TND*\n"
        f"📦 Stock : {product.stock_qty} disponible(s)\n"
        f"📝 {desc}\n\n"
        f"👉 Tapez *1* pour l'acheter\n"
        f"👉 Tapez *2* pour voir un autre produit\n"
        f"👉 Tapez *0* pour revenir au menu"
    )

# ─── 7️⃣ COMMANDE SÉCURISÉE ────────────────────────────────────────────────────

async def create_order_safe(db: AsyncSession, store: Store, customer: Customer, product_id: int) -> Optional[Order]:
    """Crée une commande de manière sécurisée avec vérification de stock."""
    try:
        stmt = select(Product).where(Product.id == product_id, Product.store_id == store.id).with_for_update()
        res = await db.execute(stmt)
        product = res.scalar_one_or_none()
        
        if not product or product.stock_qty <= 0:
            return None
            
        order = Order(
            store_id=store.id,
            customer_id=customer.id,
            status=OrderStatus.PENDING,
            items=[{
                "product_id": product.id,
                "name": product.name,
                "qty": 1,
                "unit_price": product.price
            }],
            total_amount=product.price,
            notes="Commande via Structured Agent"
        )
        
        product.stock_qty -= 1
        db.add(order)
        db.add(product)
        await db.flush()
        return order
    except Exception as e:
        logger.error(f"Safe order creation failed: {e}")
        return None

async def handle_order_confirmation(db: AsyncSession, store: Store, customer: Customer, analysis: dict, message: str) -> str:
    """Gère le tunnel de commande."""
    state = customer.conversation_state
    lang = state.get("last_lang", "fr")
    product_id = state.get("selected_product_id")
    
    if not product_id:
        state["fsm_state"] = MAIN_MENU
        customer.conversation_state = state  # BUG1 FIX
        if lang == "darija":
            return "Samahni, mal9itech l'produit mteek. Arjaa lel menu.\n\n" + send_main_menu(lang)
        return "Désolé, je ne retrouve pas votre produit. Retour au menu.\n\n" + send_main_menu(lang)

    stmt = select(Product).where(Product.id == product_id)
    res = await db.execute(stmt)
    product = res.scalar_one_or_none()
    
    if not product:
        state["fsm_state"] = BROWSING
        customer.conversation_state = state  # BUG1 FIX
        if lang == "darija":
            return "L'produit hedha wfa. Chnouwa t'heb tchouf ekher?"
        return "Ce produit n'est plus disponible. Que cherchez-vous d'autre ?"

    if message == "INIT":
        # State stays ORDER_CONFIRMATION — already set by handle_browsing
        customer.conversation_state = state  # BUG1 FIX
        if lang == "darija":
            return (
                f"📝 *Résumé mte3 l'commande*\n\n"
                f"Produit : *{product.name}*\n"
                f"Soum : *{product.price:.3f} TND*\n\n"
                f"T'heb t'confirmé l'be3a?\n"
                f"✅ Tapez *Oui* bech t'confirmé\n"
                f"❌ Tapez *Non* bech t'annulé"
            )
        return (
            f"📝 *Résumé de votre commande*\n\n"
            f"Produit : *{product.name}*\n"
            f"Total : *{product.price:.3f} TND*\n\n"
            f"Confirmez-vous l'achat ?\n"
            f"✅ Tapez *Oui* pour confirmer\n"
            f"❌ Tapez *Non* pour annuler"
        )

    if "oui" in message.lower() or "✅" in message:
        order = await create_order_safe(db, store, customer, product_id)
        if order:
            state["fsm_state"] = IDLE
            state["last_order_id"] = order.id
            state.pop("selected_product_id", None)
            customer.conversation_state = state  # BUG1 FIX
            if lang == "darija":
                return (
                    f"✅ *Commande #{order.id} t'9aydet!*\n\n"
                    f"Yaatik saha {customer.name or ''}! Taw n'kallmouk f'a9rab wa9t bech n'thabtou l'livraison."
                )
            return (
                f"✅ *Commande #{order.id} enregistrée !*\n\n"
                f"Merci {customer.name or ''} ! Nous allons vous contacter très prochainement pour valider la livraison."
            )
        else:
            state["fsm_state"] = BROWSING
            state.pop("selected_product_id", None)
            customer.conversation_state = state  # BUG1 FIX
            if lang == "darija":
                return "Samahni, l'produit wfa tawwa bedhabt. T'heb tchouf haja okhra?"
            return "Désolé, le produit vient de tomber en rupture de stock à l'instant. Souhaitez-vous voir autre chose ?"
            
    elif "non" in message.lower() or "❌" in message or "0" in message:
        state["fsm_state"] = BROWSING
        customer.conversation_state = state  # BUG1 FIX
        if lang == "darija":
            return "Mouch mochkel! Nab9a maak, chnouwa t'heb tchouf ekher?"
        return "Pas de souci ! Je reste à votre disposition. Que souhaitez-vous voir d'autre ?"
        
    else:
        customer.conversation_state = state  # BUG1 FIX (no change, awaiting Oui/Non)
        if lang == "darija":
            return "Amel mziya, confirmili b *Oui* wala *Non*."
        return "Veuillez confirmer par *Oui* ou *Non*."

# ─── 8️⃣ RELANCE CELERY ────────────────────────────────────────────────────────

from services.celery_app import celery_app

@celery_app.task(name="services.structured_agent.relance_users")
def relance_users():
    """Tâche Celery pour relancer les utilisateurs inactifs (toutes les 15 min)."""
    from models.database import AsyncSessionLocal, Customer, Store
    from utils.whatsapp_client import WhatsAppClient
    from sqlalchemy import select, and_
    import asyncio

    async def _run():
        async with AsyncSessionLocal() as db:
            now = datetime.now(timezone.utc)

            # M4 FIX: process in batches of 200 to avoid loading all customers in memory.
            # Only fetch customers who have been active (last_message_at set) and
            # are NOT in IDLE state (no point relancing idle sessions).
            stmt = (
                select(Customer)
                .where(
                    Customer.last_message_at.isnot(None),
                    Customer.conversation_state.isnot(None),
                )
                .limit(200)   # M4 FIX: batch cap per run
            )
            res = await db.execute(stmt)
            customers = res.scalars().all()

            sent_count = 0

            for customer in customers:
                state = customer.conversation_state or {}
                fsm = state.get("fsm_state", IDLE)

                # Skip idle customers — nothing to follow up on
                if fsm == IDLE:
                    continue

                # BUG3 FIX: skip if already relanced in this window.
                # relanced_at is stored as ISO string in state.
                if state.get("relanced_at"):
                    try:
                        from datetime import datetime as _dt
                        relanced_at = _dt.fromisoformat(state["relanced_at"])
                        if relanced_at.tzinfo is None:
                            relanced_at = relanced_at.replace(tzinfo=timezone.utc)
                        # Don't relance again within 2 hours of last relance
                        if (now - relanced_at).total_seconds() < 7200:
                            continue
                    except (ValueError, TypeError):
                        pass  # malformed timestamp — proceed normally

                last_msg = customer.last_message_at
                if last_msg.tzinfo is None:
                    last_msg = last_msg.replace(tzinfo=timezone.utc)

                diff_min = (now - last_msg).total_seconds() / 60

                # Only relance within the 30–60 min inactivity window
                if not (30 <= diff_min <= 60):
                    continue

                store_res = await db.execute(
                    select(Store).where(Store.id == customer.store_id, Store.is_active == True)
                )
                store = store_res.scalar_one_or_none()
                if not store:
                    continue

                wa = WhatsAppClient(store)
                emotion = customer.last_emotion or "interested"

                if emotion == "hesitant":
                    msg = "Besoin d'un petit coup de pouce pour choisir ? Je suis là pour répondre à vos questions ! 😊"
                elif emotion == "frustrated":
                    msg = "Je reviens vers vous pour m'assurer que vous avez trouvé votre bonheur. Puis-je vous aider ? 🙏"
                elif emotion == "urgent":
                    msg = "🚀 Je vois que vous étiez pressé(e) ! Ce produit est toujours disponible. Souhaitez-vous finaliser ?"
                else:
                    msg = "Toujours intéressé(e) par nos produits ? N'hésitez pas, je suis à votre écoute ! ✨"

                try:
                    await wa.send_text(customer.whatsapp_phone, msg)
                    # BUG3 FIX: record relance timestamp to prevent duplicate sends
                    state["relanced_at"] = now.isoformat()
                    customer.conversation_state = state
                    db.add(customer)
                    sent_count += 1
                except Exception as e:
                    logger.warning(f"Relance send failed for {customer.whatsapp_phone}: {e}")

            await db.commit()
            logger.info(f"relance_users: {sent_count} messages sent")

    from services.tasks import run_async
    run_async(_run())
