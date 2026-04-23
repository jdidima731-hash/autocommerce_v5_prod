"""
services/metrics.py — Prometheus custom metrics (P2-B)
=======================================================
Custom business metrics tracked across the platform.
Exposed at /metrics (Prometheus scrape endpoint).
"""

from prometheus_client import Counter, Histogram, Gauge

# ─── WhatsApp ─────────────────────────────────────────────────────────────────
wa_messages_received = Counter(
    "autocommerce_wa_messages_received_total",
    "Total WhatsApp messages received",
    ["store_id", "message_type"],
)

wa_messages_processed = Counter(
    "autocommerce_wa_messages_processed_total",
    "Total WhatsApp messages processed by agent",
    ["store_id", "status"],  # status: success | error
)

# ─── AI ───────────────────────────────────────────────────────────────────────
ai_requests_total = Counter(
    "autocommerce_ai_requests_total",
    "Total AI (OpenAI) API calls",
    ["store_id", "type"],  # type: intent | vision | reply | embedding
)

ai_request_duration = Histogram(
    "autocommerce_ai_request_duration_seconds",
    "AI request latency in seconds",
    ["type"],
    buckets=[0.5, 1.0, 2.0, 5.0, 10.0, 30.0],
)

vision_analysis_confidence = Histogram(
    "autocommerce_vision_confidence",
    "Vision analysis confidence scores",
    ["store_id"],
    buckets=[0.1, 0.3, 0.5, 0.7, 0.8, 0.9, 1.0],
)

# ─── Orders ───────────────────────────────────────────────────────────────────
orders_created_total = Counter(
    "autocommerce_orders_created_total",
    "Total orders created",
    ["store_id", "payment_provider"],
)

orders_paid_total = Counter(
    "autocommerce_orders_paid_total",
    "Total orders paid",
    ["store_id", "provider"],
)

orders_cancelled_total = Counter(
    "autocommerce_orders_cancelled_total",
    "Total orders cancelled",
    ["store_id"],
)

# ─── Circuit breakers ─────────────────────────────────────────────────────────
stock_circuit_breaker_state = Gauge(
    "autocommerce_stock_circuit_breaker_open",
    "1 if stock circuit breaker is open, 0 otherwise",
    ["store_id"],
)

# ─── Celery queues ────────────────────────────────────────────────────────────
celery_task_failures = Counter(
    "autocommerce_celery_task_failures_total",
    "Total Celery task failures",
    ["task_name"],
)

celery_task_retries = Counter(
    "autocommerce_celery_task_retries_total",
    "Total Celery task retries",
    ["task_name"],
)

# ─── FSM ──────────────────────────────────────────────────────────────────────
fsm_transitions_total = Counter(
    "autocommerce_fsm_transitions_total",
    "Total FSM conversation state transitions",
    ["store_id", "from_state", "to_state"],
)

fsm_timeouts_total = Counter(
    "autocommerce_fsm_timeouts_total",
    "Total conversation timeouts (auto-reset)",
    ["store_id"],
)
