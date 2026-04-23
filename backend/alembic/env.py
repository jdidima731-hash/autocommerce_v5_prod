"""
alembic/env.py — Fixed async-safe migration runner
Uses asyncpg engine for online migrations (compatible with Python 3.10+).
"""
import asyncio
from logging.config import fileConfig

from sqlalchemy import pool
from sqlalchemy.ext.asyncio import create_async_engine

from alembic import context

from models.database import Base  # noqa: F401 — registers all models
import models.database  # noqa

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def get_async_url() -> str:
    from config import settings
    url = settings.DATABASE_URL
    # Ensure asyncpg driver
    if "postgresql+asyncpg" not in url:
        url = url.replace("postgresql://", "postgresql+asyncpg://")
        url = url.replace("postgresql+psycopg2://", "postgresql+asyncpg://")
    return url


def run_migrations_offline() -> None:
    from config import settings
    # Offline mode uses sync URL for SQL generation
    url = settings.DATABASE_URL.replace("+asyncpg", "+psycopg2").replace("postgresql://", "postgresql+psycopg2://")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    connectable = create_async_engine(get_async_url(), poolclass=pool.NullPool)
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


async def run_migrations_online() -> None:
    # SaaS Fix: Avoid asyncio.run() inside an existing loop
    await run_async_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    # Alembic CLI handles the loop for us when calling async functions
    asyncio.run(run_migrations_online())
