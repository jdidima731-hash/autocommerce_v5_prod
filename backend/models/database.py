from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy import String, Float, Integer, Boolean, Text, DateTime, ForeignKey, JSON, Enum as SAEnum, UniqueConstraint
from sqlalchemy.sql import func
from datetime import datetime
from typing import Optional
import enum
from config import settings


# ─── Engine ────────────────────────────────────────────────────────────────────
# SaaS Fix: pool_size/max_overflow are not supported by SQLite (used in tests)
engine_kwargs = {
    "echo": settings.DEBUG,
}
if "sqlite" not in settings.DATABASE_URL:
    engine_kwargs.update({
        "pool_size": 10,
        "max_overflow": 20,
    })

engine = create_async_engine(
    settings.DATABASE_URL,
    **engine_kwargs
)

AsyncSessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def get_db() -> AsyncSession:
    async with AsyncSessionLocal() as session:
        yield session


class Base(DeclarativeBase):
    pass


# ─── Enums ─────────────────────────────────────────────────────────────────────
class OrderStatus(str, enum.Enum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    PAID = "paid"
    SHIPPED = "shipped"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"


class PaymentProvider(str, enum.Enum):
    FLOUCI = "flouci"
    CLIX = "clix"
    TNPAY = "tnpay"
    CASH = "cash"


class MessageType(str, enum.Enum):
    TEXT = "text"
    IMAGE = "image"
    AUDIO = "audio"
    INTERACTIVE = "interactive"


# ─── Models ────────────────────────────────────────────────────────────────────
class Store(Base):
    __tablename__ = "stores"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    slug: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    whatsapp_phone: Mapped[Optional[str]] = mapped_column(String(20))
    payment_config: Mapped[Optional[dict]] = mapped_column(JSON)          # encrypted keys
    stock_api_url: Mapped[Optional[str]] = mapped_column(String(500))
    stock_api_key_enc: Mapped[Optional[str]] = mapped_column(Text)        # encrypted
    ai_agent_prompt: Mapped[Optional[str]] = mapped_column(Text)
    language: Mapped[str] = mapped_column(String(5), default="fr")
    timezone: Mapped[str] = mapped_column(String(50), default="Africa/Tunis")
    logo_url: Mapped[Optional[str]] = mapped_column(String(1000))
    support_email: Mapped[Optional[str]] = mapped_column(String(255))
    order_confirmation_msg: Mapped[Optional[str]] = mapped_column(Text)
    post_payment_msg: Mapped[Optional[str]] = mapped_column(Text)
    conversation_timeout_min: Mapped[int] = mapped_column(Integer, default=30)
    # E23: per-store WhatsApp credentials (encrypted) — overrides global settings
    whatsapp_access_token_enc: Mapped[Optional[str]] = mapped_column(Text)
    whatsapp_phone_number_id: Mapped[Optional[str]] = mapped_column(String(64))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_paid: Mapped[bool] = mapped_column(Boolean, default=False)
    subscription_type: Mapped[Optional[str]] = mapped_column(String(20)) # '3months', '6months', '1year'
    subscription_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    products: Mapped[list["Product"]] = relationship("Product", back_populates="store")
    orders: Mapped[list["Order"]] = relationship("Order", back_populates="store")
    users: Mapped[list["User"]] = relationship("User", back_populates="store")


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    store_id: Mapped[int] = mapped_column(ForeignKey("stores.id"), index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True)
    hashed_password: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(50), default="admin") # 'super_admin' or 'admin'
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    store: Mapped["Store"] = relationship("Store", back_populates="users")


class Product(Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    store_id: Mapped[int] = mapped_column(ForeignKey("stores.id"), index=True)
    external_code: Mapped[Optional[str]] = mapped_column(String(100), index=True)
    name: Mapped[str] = mapped_column(String(500))
    description: Mapped[Optional[str]] = mapped_column(Text)
    price: Mapped[float] = mapped_column(Float)
    stock_qty: Mapped[int] = mapped_column(Integer, default=0)
    stock_reserved: Mapped[int] = mapped_column(Integer, default=0)  # E19: reserved by confirmed orders
    category: Mapped[Optional[str]] = mapped_column(String(100))
    tags: Mapped[Optional[list]] = mapped_column(JSON)                    # ["nike","t-shirt","black"]
    image_url: Mapped[Optional[str]] = mapped_column(String(1000))
    embedding: Mapped[Optional[list]] = mapped_column(JSON)               # text embedding vector
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    store: Mapped["Store"] = relationship("Store", back_populates="products")


class Customer(Base):
    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    store_id: Mapped[int] = mapped_column(ForeignKey("stores.id"), index=True)
    whatsapp_phone: Mapped[str] = mapped_column(String(20), index=True)
    name: Mapped[Optional[str]] = mapped_column(String(255))
    conversation_state: Mapped[Optional[dict]] = mapped_column(JSON)
    last_emotion: Mapped[Optional[str]] = mapped_column(String(50))
    preferences: Mapped[Optional[dict]] = mapped_column(JSON)
    language: Mapped[str] = mapped_column(String(5), default="fr")
    last_message_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    orders: Mapped[list["Order"]] = relationship("Order", back_populates="customer")

    __table_args__ = (
        # E22: unique constraint prevents race condition creating duplicate customers
        # for the same phone number in the same store
        UniqueConstraint("store_id", "whatsapp_phone", name="uq_customers_store_phone"),
    )


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    store_id: Mapped[int] = mapped_column(ForeignKey("stores.id"), index=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), index=True)
    status: Mapped[OrderStatus] = mapped_column(SAEnum(OrderStatus), default=OrderStatus.PENDING)
    items: Mapped[list] = mapped_column(JSON)                              # [{product_id, name, qty, unit_price}]
    total_amount: Mapped[float] = mapped_column(Float)
    payment_provider: Mapped[Optional[PaymentProvider]] = mapped_column(SAEnum(PaymentProvider))
    payment_transaction_id: Mapped[Optional[str]] = mapped_column(String(255))
    payment_event_id: Mapped[Optional[str]] = mapped_column(String(255), unique=True)  # idempotency
    delivery_address: Mapped[Optional[str]] = mapped_column(Text)
    delivery_name: Mapped[Optional[str]] = mapped_column(String(255))   # P0-7: customer name collected by agent
    notes: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    store: Mapped["Store"] = relationship("Store", back_populates="orders")
    customer: Mapped["Customer"] = relationship("Customer", back_populates="orders")


class WhatsAppMessage(Base):
    __tablename__ = "whatsapp_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    store_id: Mapped[int] = mapped_column(ForeignKey("stores.id"), index=True)
    wa_message_id: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    from_phone: Mapped[str] = mapped_column(String(20))
    message_type: Mapped[MessageType] = mapped_column(SAEnum(MessageType))
    content: Mapped[Optional[str]] = mapped_column(Text)
    media_id: Mapped[Optional[str]] = mapped_column(String(255))
    ai_analysis: Mapped[Optional[dict]] = mapped_column(JSON)             # vision result
    ai_response: Mapped[Optional[str]] = mapped_column(Text)
    processed: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class StorePhoneMapping(Base):
    """Maps a WhatsApp phone_number_id → store_id for real multi-tenant routing."""
    __tablename__ = "store_phone_mappings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    phone_number_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    store_id: Mapped[int] = mapped_column(ForeignKey("stores.id", ondelete="CASCADE"), index=True)
    display_phone: Mapped[Optional[str]] = mapped_column(String(20))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    store: Mapped["Store"] = relationship("Store")


# ─── P1: Conversation state FSM log ──────────────────────────────────────────
class ConversationLog(Base):
    __tablename__ = "conversation_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    store_id: Mapped[int] = mapped_column(ForeignKey("stores.id", ondelete="CASCADE"), index=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"), index=True)
    from_state: Mapped[Optional[str]] = mapped_column(String(50))
    to_state: Mapped[str] = mapped_column(String(50))
    trigger: Mapped[Optional[str]] = mapped_column(String(100))
    payload: Mapped[Optional[dict]] = mapped_column(JSON)
    order_id: Mapped[Optional[int]] = mapped_column(ForeignKey("orders.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# ─── P1: Audit log ───────────────────────────────────────────────────────────
class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    store_id: Mapped[int] = mapped_column(ForeignKey("stores.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    action: Mapped[str] = mapped_column(String(100))
    resource_type: Mapped[Optional[str]] = mapped_column(String(50))
    resource_id: Mapped[Optional[str]] = mapped_column(String(50))
    detail: Mapped[Optional[dict]] = mapped_column(JSON)
    ip_address: Mapped[Optional[str]] = mapped_column(String(45))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
