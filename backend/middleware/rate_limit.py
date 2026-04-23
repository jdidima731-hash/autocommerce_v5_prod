"""
middleware/rate_limit.py — HTTP rate limiting (P2-C)
=====================================================
Uses slowapi (Starlette-compatible) backed by Redis.

Limits applied:
  - Auth endpoints: 10/minute per IP (brute-force protection)
  - WhatsApp webhook: 300/minute per IP (Meta sends bursts)
  - AI vision upload: 20/minute per tenant
  - General API: 120/minute per IP
"""

from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

# Use Redis as backend for distributed rate limiting across workers
from config import settings

import os
# SaaS Fix: Use in-memory storage for tests to avoid Redis connection errors
storage_uri = settings.REDIS_URL
if os.getenv("PYTEST_CURRENT_TEST") or os.getenv("DISABLE_RATE_LIMIT") == "1":
    storage_uri = "memory://"

limiter = Limiter(
    key_func=get_remote_address,
    storage_uri=storage_uri,
    default_limits=["120/minute"],
)

__all__ = ["limiter", "RateLimitExceeded", "_rate_limit_exceeded_handler", "SlowAPIMiddleware"]
