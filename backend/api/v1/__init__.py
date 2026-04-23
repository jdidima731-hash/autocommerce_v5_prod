from fastapi import APIRouter
from .auth import router as auth_router
from .whatsapp import router as whatsapp_router
from .payments import router as payments_router
from .orders import router as orders_router
from .stock import router as stock_router
from .ai import router as ai_router
from .settings import router as settings_router
from .conversations import router as conversations_router
from .health import router as health_router
from .billing import router as billing_router

router = APIRouter()
router.include_router(auth_router)
router.include_router(whatsapp_router)
router.include_router(payments_router)
router.include_router(orders_router)
router.include_router(stock_router)
router.include_router(ai_router)
router.include_router(settings_router)
router.include_router(conversations_router)
router.include_router(billing_router)
router.include_router(health_router)
