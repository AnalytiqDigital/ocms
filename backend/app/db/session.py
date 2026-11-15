"""Async engine and request-scoped session dependency."""

import os
from collections.abc import AsyncIterator
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import get_settings

settings = get_settings()

_engine_options: dict[str, Any] = {"echo": settings.db_echo}
if os.getenv("VERCEL"):
    # Each serverless invocation is isolated, so a pool would leak connections
    # against the provider's per-role limit. Open one connection per request.
    _engine_options["poolclass"] = NullPool
elif not settings.database_url.startswith("sqlite"):
    _engine_options["pool_pre_ping"] = True
    _engine_options["pool_size"] = 10
    _engine_options["max_overflow"] = 20

engine = create_async_engine(settings.database_url, **_engine_options)

SessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def get_db() -> AsyncIterator[AsyncSession]:
    async with SessionLocal() as session:
        yield session
