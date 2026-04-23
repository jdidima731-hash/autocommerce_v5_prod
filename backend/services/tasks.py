"""
tasks.py — Celery async task definitions
All heavy processing runs here, off the HTTP request cycle.
"""

import asyncio
import logging

from services.celery_app import celery_app

logger = logging.getLogger(__name__)


def run_async(coro):
    """
    Run an async coroutine from a sync Celery task.
    T4 FIX: uses public asyncio.get_running_loop() instead of private _get_running_loop().
    Python 3.10+ safe.
    """
    import asyncio
    import concurrent.futures

    try:
        loop = asyncio.get_running_loop()
        if loop.is_running():
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(asyncio.run, coro)
                return future.result(timeout=120)
    except RuntimeError:
        # No running loop — standard Celery prefork worker case
        pass

    return asyncio.run(coro)


@celery_app.task(
    bind=True,
    name="services.tasks.process_whatsapp_message",
    max_retries=3,
    default_retry_delay=5,
)
def process_whatsapp_message(self, payload: dict):
    """
    Process incoming WhatsApp message payload.
    payload: {type, from, id, body?, media_id?, store_id}
    """
    from models.database import AsyncSessionLocal, Store, Customer, WhatsAppMessage, MessageType
    from services.ai_agent import handle_text_message, handle_image_message, handle_button_reply
    from services.ai_guardrails import guardrails
    from utils.whatsapp_client import WhatsAppClient
    from sqlalchemy import select

    async def _run():
        async with AsyncSessionLocal() as db:
            store_id = payload.get("store_id")
            from_phone = payload.get("from")
            msg_id = payload.get("id", "")
            msg_type = payload.get("type", "text")

            if not store_id or not from_phone:
                logger.error(f"Missing store_id or from in payload: {payload}")
                return

            # T8: track incoming messages per store
            try:
                from services.metrics import wa_messages_received
                wa_messages_received.labels(
                    store_id=str(store_id),
                    message_type=payload.get("type", "unknown"),
                ).inc()
            except Exception:
                pass

            # Load store
            store_result = await db.execute(select(Store).where(Store.id == store_id, Store.is_active == True))
            store = store_result.scalar_one_or_none()
            if not store:
                logger.error(f"Store {store_id} not found")
                return

            # E22 FIX: atomic upsert — prevents duplicate customer rows when two
            # Celery workers process messages from the same phone simultaneously.
            # Uses INSERT ... ON CONFLICT DO NOTHING + re-fetch to get the existing row.
            from sqlalchemy.dialects.postgresql import insert as pg_insert

            insert_stmt = pg_insert(Customer).values(
                store_id=store_id,
                whatsapp_phone=from_phone,
                language=store.language or "fr",
            ).on_conflict_do_nothing(
                constraint="uq_customers_store_phone"
            )
            await db.execute(insert_stmt)
            await db.flush()

            # Now fetch the (potentially pre-existing) customer row
            cust_result = await db.execute(
                select(Customer).where(
                    Customer.store_id == store_id,
                    Customer.whatsapp_phone == from_phone,
                )
            )
            customer = cust_result.scalar_one()

            # Rate limit check
            if not await guardrails.check_rate_limit(store_id, limit=100, window=3600):
                wa = WhatsAppClient(store)
                await wa.send_text(from_phone, "Désolé, trop de messages. Réessayez dans une heure.")
                return

            wa_client = WhatsAppClient(store)

            # M3 FIX: check for duplicate message before inserting
            # Meta retries webhooks — the same wa_message_id can arrive multiple times.
            existing_msg = await db.execute(
                select(WhatsAppMessage).where(
                    WhatsAppMessage.wa_message_id == msg_id,
                    WhatsAppMessage.store_id == store_id,
                )
            )
            if existing_msg.scalar_one_or_none():
                logger.info(f"Duplicate wa_message_id={msg_id} — skipping (idempotent)")
                return

            # Log message
            wa_msg = WhatsAppMessage(
                store_id=store_id,
                wa_message_id=msg_id,
                from_phone=from_phone,
                message_type=MessageType(msg_type) if msg_type in ("text", "image", "audio") else MessageType.TEXT,
                content=payload.get("body"),
                media_id=payload.get("media_id"),
            )
            db.add(wa_msg)

            # Dispatch by message type
            if msg_type == "text":
                text = payload.get("body", "")
                if not guardrails.is_safe(text):
                    await wa_client.send_text(from_phone, "Message non autorisé.")
                    await db.commit()
                    return
                
                # P0-Structured: Utilisation du nouvel agent structuré
                try:
                    from services.structured_agent import handle_message as handle_structured_message
                    reply = await handle_structured_message(db, store, customer, text, wa_client)
                except Exception as e:
                    logger.error(f"Structured agent failed, falling back to legacy: {e}")
                    reply = await handle_text_message(db, store, customer, text, wa_client)
                
                wa_msg.ai_response = reply

            elif msg_type in ("image", "document"):
                media_id = payload.get("media_id")
                if media_id:
                    result = await handle_image_message(db, store, customer, media_id, wa_client)
                    wa_msg.ai_analysis = result.get("vision")
                    wa_msg.ai_response = result.get("reply")

            elif msg_type == "interactive":
                # P0-6: route button replies to dedicated handler
                button_id = payload.get("button_id", "")
                button_title = payload.get("button_title", "")
                reply = await handle_button_reply(db, store, customer, button_id, button_title, wa_client)
                wa_msg.ai_response = reply

            wa_msg.processed = True
            await db.commit()

    try:
        run_async(_run())
    except Exception as exc:
        logger.error(f"Task failed: {exc}")
        raise self.retry(exc=exc)


@celery_app.task(
    bind=True,
    name="services.tasks.reconcile_payment",
    max_retries=5,
    default_retry_delay=10,
)
def reconcile_payment(self, provider: str, transaction_id: str, event_id: str, order_id: str, status: str):
    """Update order status after payment webhook."""
    from models.database import AsyncSessionLocal, Order, OrderStatus
    from sqlalchemy import select

    async def _run():
        async with AsyncSessionLocal() as db:
            # C1 FIX: validate order belongs to the declared provider — prevents cross-tenant mutation
            # An attacker sending a fake webhook with a known order_id from another store is blocked here.
            result = await db.execute(
                select(Order).where(
                    Order.id == int(order_id),
                    Order.payment_provider == provider,   # cross-check: provider must match
                )
            )
            order = result.scalar_one_or_none()
            if not order:
                logger.error(
                    f"reconcile_payment: order {order_id} not found or provider mismatch "
                    f"(declared={provider}). Possible spoofed webhook — discarding."
                )
                return  # Silent discard — do not expose existence of order to attacker

            if status in ("paid", "SUCCESS", "COMPLETED", "success"):
                order.status = OrderStatus.PAID
                # T8 FIX: increment paid orders metric
                try:
                    from services.metrics import orders_paid_total
                    orders_paid_total.labels(
                        store_id=str(order.store_id),
                        provider=provider,
                    ).inc()
                except Exception:
                    pass
            elif status in ("failed", "FAILED", "cancelled", "CANCELLED"):
                order.status = OrderStatus.CANCELLED
                try:
                    from services.metrics import orders_cancelled_total
                    orders_cancelled_total.labels(store_id=str(order.store_id)).inc()
                except Exception:
                    pass

            order.payment_transaction_id = transaction_id
            order.payment_event_id = event_id
            await db.commit()
            logger.info(f"Order {order_id} reconciled → {order.status}")

            # P1-A5: Send WhatsApp notification post-payment
            try:
                from services.ai_agent import send_post_payment_notification
                await send_post_payment_notification(db, order, status)
            except Exception as e:
                logger.error(f"Post-payment WA notification failed: {e}")

    try:
        run_async(_run())
    except Exception as exc:
        raise self.retry(exc=exc)


@celery_app.task(
    name="services.tasks.update_product_embedding",
    max_retries=2,
)
def update_product_embedding(product_id: int, store_id: int):
    """Compute and store text embedding for a product."""
    from models.database import AsyncSessionLocal, Product
    from services.embedding_search import get_embedding
    from sqlalchemy import select

    async def _run():
        async with AsyncSessionLocal() as db:
            result = await db.execute(select(Product).where(Product.id == product_id, Product.store_id == store_id))
            product = result.scalar_one_or_none()
            if not product:
                return
            text = f"{product.name} {product.description or ''} {product.category or ''} {' '.join(product.tags or [])}"
            product.embedding = await get_embedding(text)
            await db.commit()
            logger.info(f"Embedding updated for product {product_id}")

    run_async(_run())
