"""Shared async database and API client fixtures."""

import os
from collections.abc import AsyncIterator, Callable

# Configure the process before the application modules read settings: tests
# must never depend on a running Redis or Celery broker.
os.environ.setdefault("CACHE_BACKEND", "memory")
os.environ.setdefault("CELERY_TASK_ALWAYS_EAGER", "true")
os.environ.setdefault("CELERY_TASK_EAGER_PROPAGATES", "true")

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import StaticPool

from app.core.cache import get_cache
from app.db.base import Base
from app.db.seed import seed_database
from app.db.session import get_db
from app.main import app

TEST_ADMIN_EMAIL = "admin@ocms.example.com"
TEST_ADMIN_PASSWORD = "TestAdmin@2026"
TEST_ADMIN_FIRST_NAME = "Test"
TEST_ADMIN_LAST_NAME = "Administrator"
TEST_ADMIN_RANK = "Colonel"

SessionFactory = async_sessionmaker[AsyncSession]


@pytest.fixture(autouse=True)
async def clear_eligibility_cache() -> AsyncIterator[None]:
    """Keep cached eligibility pages from leaking between tests."""
    await get_cache().clear()
    yield
    await get_cache().clear()


@pytest.fixture
async def session_factory() -> AsyncIterator[SessionFactory]:
    engine = create_async_engine(
        "sqlite+aiosqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(
        bind=engine, class_=AsyncSession, expire_on_commit=False, autoflush=False
    )
    yield factory
    await engine.dispose()


@pytest.fixture
async def seeded_factory(
    session_factory: SessionFactory,
) -> AsyncIterator[SessionFactory]:
    async with session_factory() as session:
        await seed_database(
            session,
            admin_email=TEST_ADMIN_EMAIL,
            admin_password=TEST_ADMIN_PASSWORD,
            admin_first_name=TEST_ADMIN_FIRST_NAME,
            admin_last_name=TEST_ADMIN_LAST_NAME,
            admin_rank=TEST_ADMIN_RANK,
        )
    yield session_factory


@pytest.fixture
async def client(seeded_factory: SessionFactory) -> AsyncIterator[AsyncClient]:
    async def override_get_db() -> AsyncIterator[AsyncSession]:
        async with seeded_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def make_user(
    seeded_factory: SessionFactory,
) -> Callable[..., object]:
    from sqlalchemy import select

    from app.core.security import hash_password
    from app.models.rbac import Role
    from app.models.user import User

    async def _make_user(
        *,
        email: str,
        password: str,
        role_code: str = "officer",
        is_active: bool = True,
    ) -> User:
        async with seeded_factory() as session:
            role = await session.scalar(select(Role).where(Role.code == role_code))
            assert role is not None
            user = User(
                email=email,
                password_hash=hash_password(password),
                first_name="Test",
                last_name="Officer",
                rank="Captain",
                is_active=is_active,
            )
            user.roles = [role]
            session.add(user)
            await session.commit()
            return user

    return _make_user
