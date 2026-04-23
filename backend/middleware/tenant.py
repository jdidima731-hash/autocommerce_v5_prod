from fastapi import Request, HTTPException
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response
from contextvars import ContextVar
from jose import jwt, JWTError
from config import settings
from middleware.current_user import current_user_id

# ─── Context var — accessible anywhere in the request cycle ───────────────────
current_tenant_id: ContextVar[int | None] = ContextVar("tenant_id", default=None)
current_user_role: ContextVar[str | None] = ContextVar("user_role", default=None)

# C2 FIX: separate exact matches from prefix matches to prevent bypass attacks.
# e.g. /api/v1/payments/webhookEVIL would bypass a naive startswith("/api/v1/payments/webhook")
PUBLIC_EXACT = frozenset({
    "/health",
    "/health/db",
    "/health/redis",
    "/health/detailed",
    "/metrics",
    "/docs",
    "/redoc",
    "/openapi.json",
    "/api/v1/auth/login",
    "/api/v1/auth/register",
    "/api/v1/auth/refresh",
    "/api/v1/auth/logout",
})

# These are genuinely prefix-based (Meta sends /webhook?hub.mode=subscribe etc.)
PUBLIC_PREFIXES = (
    "/api/v1/whatsapp/webhook",    # GET (verify) + POST (messages)
    "/api/v1/payments/webhook",   # /webhook/flouci, /webhook/clix, /webhook/tnpay
                                    # Note trailing slash: /webhookEVIL will NOT match
)


def _is_public(path: str) -> bool:
    if path in PUBLIC_EXACT:
        return True
    return any(path.startswith(p) for p in PUBLIC_PREFIXES)


class TenantMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        if _is_public(request.url.path):
            return await call_next(request)

        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="Authorization header missing or malformed")

        token = auth_header.split(" ", 1)[1]
        try:
            payload = jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=["HS256"])
            store_id = payload.get("store_id")
            role = payload.get("role", "viewer")

            if store_id is None:
                raise HTTPException(status_code=401, detail="Token missing store_id")

            current_tenant_id.set(int(store_id))
            current_user_role.set(role)
            request.state.store_id = int(store_id)
            request.state.role = role
            # E12: populate user_id for audit logging
            user_id = payload.get("user_id")
            if user_id:
                current_user_id.set(int(user_id))
                request.state.user_id = int(user_id)

        except JWTError as e:
            raise HTTPException(status_code=401, detail=f"Invalid token: {e}")

        return await call_next(request)


def require_role(*roles: str):
    """Dependency: enforce role-based access."""
    from fastapi import Depends

    async def checker(request: Request):
        role = getattr(request.state, "role", None)
        if role not in roles:
            raise HTTPException(status_code=403, detail=f"Role '{role}' not allowed. Required: {roles}")
        return role

    return Depends(checker)
