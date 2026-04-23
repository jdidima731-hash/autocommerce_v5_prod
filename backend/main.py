"""
main.py — AutoCommerce V5 Entry Point
======================================
FastAPI app with:
  - Multi-tenant JWT middleware
  - Alembic auto-migrations on startup
  - Sentry error tracking
  - Structured JSON logging
  - CORS
"""
import logging
import os
from contextlib import asynccontextmanager
import structlog
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from config import settings
from middleware.tenant import TenantMiddleware
from middleware.rate_limit import limiter, RateLimitExceeded, _rate_limit_exceeded_handler, SlowAPIMiddleware
from middleware.trace_id import TraceIDMiddleware
from middleware.body_limit import BodySizeLimitMiddleware
from api.v1 import router as api_router
from api.v1.health import router as health_router
from api.v1.super_admin import router as super_admin_router
from models.database import engine, Base

# ─── Logging ──────────────────────────────────────────────────────────────────
structlog.configure(
    processors=[
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.JSONRenderer(),
    ],
    wrapper_class=structlog.stdlib.BoundLogger,
    context_class=dict,
    logger_factory=structlog.stdlib.LoggerFactory(),
    cache_logger_on_first_use=True,
)
logging.basicConfig(level=logging.DEBUG if settings.DEBUG else logging.INFO)
logger = structlog.get_logger()

# ─── Lifespan ─────────────────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("AutoCommerce V5 starting", env=settings.ENV)
    # Sentry
    if settings.SENTRY_DSN:
        import sentry_sdk
        sentry_sdk.init(
            dsn=settings.SENTRY_DSN,
            traces_sample_rate=0.2,
            environment=settings.ENV,
        )
        logger.info("Sentry initialized")
    
    # Database migrations are now CLI-only (SaaS best practice)
    logger.info("Database connection ready (migrations handled via CLI)")
    yield
    logger.info("AutoCommerce V5 shutting down")
    await engine.dispose()

# ─── App ──────────────────────────────────────────────────────────────────────
app = FastAPI(
    title="AutoCommerce V5",
    description="AI-powered WhatsApp e-commerce SaaS — Vision + Multi-Tenant + Payments",
    version="5.0.0",
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url="/redoc" if settings.DEBUG else None,
    lifespan=lifespan,
)

# T7 FIX: wire slowapi rate limiter
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

if os.getenv("SKIP_LIMITER") != "1":
    app.add_middleware(SlowAPIMiddleware)

app.add_middleware(TraceIDMiddleware)   # E18: X-Request-ID on every request
app.add_middleware(BodySizeLimitMiddleware)  # E6+E17: body size enforcement

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS.split(","),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
)

# Tenant isolation
app.add_middleware(TenantMiddleware)

# Routes
app.include_router(api_router, prefix="/api/v1")
app.include_router(super_admin_router, prefix="/api/v1")
app.include_router(health_router)  # /health, /health/detailed, /health/db, /health/redis

# P2-B: Prometheus metrics at /metrics
try:
    from prometheus_fastapi_instrumentator import Instrumentator
    Instrumentator(
        should_group_status_codes=True,
        should_ignore_untemplated=True,
        excluded_handlers=["/metrics", "/health"],
    ).instrument(app).expose(app)
except ImportError:
    pass  # prometheus_fastapi_instrumentator not installed — metrics disabled

# ─── Global error handler ─────────────────────────────────────────────────────
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error("Unhandled exception", path=request.url.path, error=str(exc))
    return JSONResponse(
        status_code=500,
        content={"error": "Internal server error"},
    )
