import os
import asyncio
import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from unittest.mock import AsyncMock, MagicMock, patch

# ── Override env before any app imports ───────────────────────────────────────
os.environ["PYTEST_CURRENT_TEST"] = "1"
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
os.environ.setdefault("DISABLE_RATE_LIMIT", "1")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-pytest-only")
os.environ.setdefault("ENCRYPTION_KEY", "AZPYERyizS47ts6PZg0c20NNKFyE_Cf0ygdCLbA90CI=")
os.environ.setdefault("WHATSAPP_ACCESS_TOKEN", "test_wa_token")
os.environ.setdefault("WHATSAPP_APP_SECRET", "test_app_secret")
os.environ.setdefault("WHATSAPP_VERIFY_TOKEN", "test_verify_token")
os.environ.setdefault("WHATSAPP_PHONE_NUMBER_ID", "test_phone_id")
os.environ.setdefault("OPENAI_API_KEY", "sk-test-key")

from models.database import Base, get_db
from main import app

@pytest_asyncio.fixture(scope="session")
def event_loop():
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()

@pytest_asyncio.fixture(scope="session")
async def db_engine():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()

@pytest_asyncio.fixture
async def db_session(db_engine):
    async_session = async_sessionmaker(db_engine, expire_on_commit=False, class_=AsyncSession)
    async with async_session() as session:
        yield session
        await session.rollback()

@pytest_asyncio.fixture
async def client(db_session):
    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    # Setup mock redis client
    mock_redis = AsyncMock()
    mock_redis.get.return_value = None
    mock_redis.setex.return_value = True
    mock_redis.set.return_value = True
    mock_redis.delete.return_value = True
    mock_redis.exists.return_value = False
    
    # Patch Redis and AI Guardrails
    with patch("services.redis_lock.lock_service.acquire", new_callable=AsyncMock, return_value=True), \
         patch("services.ai_guardrails.guardrails.check_rate_limit", new_callable=AsyncMock, return_value=True), \
         patch("services.ai_guardrails.get_redis", return_value=mock_redis), \
         patch("services.embedding_search.get_redis", return_value=mock_redis), \
         patch("services.redis_lock.get_redis", return_value=mock_redis), \
         patch("services.stock_service.get_redis", return_value=mock_redis), \
         patch("api.v1.billing.get_redis", return_value=mock_redis), \
         patch("api.v1.auth.get_redis", return_value=mock_redis):
        
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test", follow_redirects=True) as c:
            yield c

    app.dependency_overrides.clear()

@pytest_asyncio.fixture
async def auth_headers(client):
    resp = await client.post("/api/v1/auth/register", json={
        "email": "test@example.com",
        "password": "Password123",
        "store_name": "Test Store"
    })
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}

def make_token(store_id: int, role: str = "admin"):
    from jose import jwt
    from config import settings
    from datetime import datetime, timedelta
    payload = {
        "store_id": store_id,
        "role": role,
        "exp": datetime.utcnow() + timedelta(hours=24),
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm="HS256")
