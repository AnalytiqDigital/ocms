"""Authentication and authorization API tests."""

from collections.abc import Callable
from datetime import timedelta
from uuid import UUID

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import get_settings
from app.core.permissions import ALL_PERMISSIONS
from app.core.security import create_access_token
from app.models.user import User
from tests.conftest import TEST_ADMIN_EMAIL, TEST_ADMIN_PASSWORD


async def _get_user_id(
    factory: async_sessionmaker[AsyncSession], email: str = TEST_ADMIN_EMAIL
) -> str:
    async with factory() as session:
        user = await session.scalar(select(User).where(User.email == email))
        assert user is not None
        return str(user.id)


async def test_login_sets_secure_session_cookie(client: AsyncClient) -> None:
    response = await client.post(
        "/api/v1/auth/login",
        json={"email": TEST_ADMIN_EMAIL, "password": TEST_ADMIN_PASSWORD},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["access_token"]
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == get_settings().access_token_expire_seconds
    assert body["user"]["email"] == TEST_ADMIN_EMAIL
    assert body["user"]["roles"][0]["code"] == "super_admin"
    assert "password_hash" not in body["user"]

    set_cookie = response.headers["set-cookie"].lower()
    assert f"{get_settings().session_cookie_name}=" in set_cookie
    assert "httponly" in set_cookie
    assert "samesite=lax" in set_cookie


async def test_login_is_case_insensitive_for_email(client: AsyncClient) -> None:
    response = await client.post(
        "/api/v1/auth/login",
        json={"email": TEST_ADMIN_EMAIL.upper(), "password": TEST_ADMIN_PASSWORD},
    )

    assert response.status_code == 200


async def test_login_rejects_wrong_password(client: AsyncClient) -> None:
    response = await client.post(
        "/api/v1/auth/login",
        json={"email": TEST_ADMIN_EMAIL, "password": "WrongPassword!1"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid email or password."
    assert "set-cookie" not in response.headers


async def test_login_rejects_unknown_email(client: AsyncClient) -> None:
    response = await client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@ocms.example.com", "password": TEST_ADMIN_PASSWORD},
    )

    assert response.status_code == 401


async def test_login_rejects_inactive_account(
    client: AsyncClient,
    seeded_factory: async_sessionmaker[AsyncSession],
) -> None:
    await client.post(
        "/api/v1/auth/login",
        json={"email": TEST_ADMIN_EMAIL, "password": TEST_ADMIN_PASSWORD},
    )

    async with seeded_factory() as session:
        user = await session.scalar(select(User).where(User.email == TEST_ADMIN_EMAIL))
        assert user is not None
        user.is_active = False
        await session.commit()

    response = await client.post(
        "/api/v1/auth/login",
        json={"email": TEST_ADMIN_EMAIL, "password": TEST_ADMIN_PASSWORD},
    )
    assert response.status_code == 401


async def test_me_requires_authentication(client: AsyncClient) -> None:
    response = await client.get("/api/v1/auth/me")

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


async def test_me_uses_http_only_cookie(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/auth/login",
        json={"email": TEST_ADMIN_EMAIL, "password": TEST_ADMIN_PASSWORD},
    )

    response = await client.get("/api/v1/auth/me")

    assert response.status_code == 200
    user = response.json()
    assert user["email"] == TEST_ADMIN_EMAIL
    assert user["full_name"] == "Test Administrator"
    assert "dashboard:view" in user["permissions"]


async def test_me_accepts_bearer_token(client: AsyncClient) -> None:
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": TEST_ADMIN_EMAIL, "password": TEST_ADMIN_PASSWORD},
    )
    token = login.json()["access_token"]

    response = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200


async def test_expired_token_is_rejected(
    client: AsyncClient,
    seeded_factory: async_sessionmaker[AsyncSession],
) -> None:
    user_id = await _get_user_id(seeded_factory)
    expired_token, _ = create_access_token(
        UUID(user_id),
        ["super_admin"],
        expires_delta=timedelta(minutes=-1),
    )

    response = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )

    assert response.status_code == 401


async def test_logout_clears_session(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/auth/login",
        json={"email": TEST_ADMIN_EMAIL, "password": TEST_ADMIN_PASSWORD},
    )

    logout = await client.post("/api/v1/auth/logout")
    assert logout.status_code == 204

    me = await client.get("/api/v1/auth/me")
    assert me.status_code == 401


async def test_super_admin_can_list_roles(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/auth/login",
        json={"email": TEST_ADMIN_EMAIL, "password": TEST_ADMIN_PASSWORD},
    )

    response = await client.get("/api/v1/admin/roles")

    assert response.status_code == 200
    roles = response.json()
    assert len(roles) == 7
    super_admin = next(role for role in roles if role["code"] == "super_admin")
    assert {code for code in super_admin["permission_codes"]} == {
        permission.value for permission in ALL_PERMISSIONS
    }


async def test_officer_is_forbidden_from_admin_roles(
    client: AsyncClient,
    make_user: Callable[..., object],
) -> None:
    await make_user(
        email="officer@ocms.example.com",
        password="Officer@2026",
        role_code="officer",
    )

    login = await client.post(
        "/api/v1/auth/login",
        json={"email": "officer@ocms.example.com", "password": "Officer@2026"},
    )
    assert login.status_code == 200
    assert "roles:manage" not in login.json()["user"]["permissions"]

    response = await client.get("/api/v1/admin/roles")
    assert response.status_code == 403


async def test_health_reports_database_connection(client: AsyncClient) -> None:
    response = await client.get("/health")

    assert response.status_code == 200
    assert response.json()["database"] == "connected"


async def test_api_health_alias_reports_database_connection(
    client: AsyncClient,
) -> None:
    response = await client.get("/api/health")

    assert response.status_code == 200
    assert response.json()["database"] == "connected"
