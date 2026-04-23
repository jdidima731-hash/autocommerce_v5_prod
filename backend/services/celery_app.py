"""celery_app.py — Celery worker configuration"""

from celery import Celery
from config import settings


def _route_to_dlq(dlq_name: str):
    """M5: Returns an on_failure callback that logs and routes failed tasks to DLQ."""
    def on_failure(self, exc, task_id, args, kwargs, einfo):
        import logging
        import json as _json
        logger = logging.getLogger("celery.dlq")
        logger.error(
            f"TASK DEAD — routed to {dlq_name}",
            extra={
                "task": self.name,
                "task_id": task_id,
                "dlq": dlq_name,
                "error": str(exc),
                "args": str(args)[:200],
            }
        )
        # Push a record to the DLQ for manual inspection/replay
        try:
            from services.redis_lock import _redis
            import asyncio
            record = _json.dumps({
                "task": self.name,
                "task_id": task_id,
                "args": args,
                "kwargs": kwargs,
                "error": str(exc),
            })
            asyncio.run(_redis.rpush(f"dlq:{dlq_name}", record))
        except Exception as e:
            logger.error(f"Failed to push to DLQ {dlq_name}: {e}")
    return on_failure


def make_celery() -> Celery:
    app = Celery("autocommerce_v5")
    app.config_from_object({
        "broker_url": settings.REDIS_URL,
        "result_backend": settings.REDIS_URL,
        "task_serializer": "json",
        "accept_content": ["json"],
        "result_serializer": "json",
        "timezone": "Africa/Tunis",
        "enable_utc": True,
        "task_acks_late": True,
        "task_reject_on_worker_lost": True,
        "worker_prefetch_multiplier": 1,
        "broker_transport_options": {"visibility_timeout": 3600},

        # M5 FIX: Dead Letter Queue — failed tasks after max_retries go to dedicated queues
        # Monitor with: celery inspect reserved -A services.celery_app.celery_app
        "task_routes": {
            "services.tasks.process_whatsapp_message": {"queue": "whatsapp"},
            "services.tasks.reconcile_payment": {"queue": "payments"},
            "services.tasks.update_product_embedding": {"queue": "embeddings"},
            "services.structured_agent.relance_users": {"queue": "relance"},  # BUG2 FIX: dedicated queue
        },

        # Dead-letter queues — tasks that exhaust retries are routed here
        # These queues are monitored by Flower + can be replayed manually
        "task_queues": {
            "whatsapp": {},
            "payments": {},
            "embeddings": {},
            "relance": {},           # BUG2 FIX: relance queue
            "whatsapp.dlq": {},
            "payments.dlq": {},
        },

        "task_default_retry_policy": {
            "max_retries": 3,
            "interval_start": 2,
            "interval_step": 2,
            "interval_max": 30,
        },

        # BUG2 FIX: Schedule relance_users every 15 minutes via Celery Beat.
        # Without this, the task is defined but NEVER triggered in production.
        "beat_schedule": {
            "relance-inactive-users": {
                "task": "services.structured_agent.relance_users",
                "schedule": 900.0,  # every 15 minutes
            },
        },

        # On final failure, route to DLQ instead of silently dropping
        "task_annotations": {
            "services.tasks.process_whatsapp_message": {
                "on_failure": _route_to_dlq("whatsapp.dlq"),
            },
            "services.tasks.reconcile_payment": {
                "on_failure": _route_to_dlq("payments.dlq"),
            },
        },

        "imports": ["services.tasks", "services.structured_agent"],  # BUG2 FIX: register relance_users task
    })
    return app


celery_app = make_celery()
