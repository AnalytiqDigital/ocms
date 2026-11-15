"""PT-11 security hardening: TOTP second factor, session policy, soft deletes."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import pyotp
import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import get_settings
from app.core.security import create_access_token, create_challenge_token
from app.core.totp import (
    TotpReplayError,
    current_counter,
    decrypt_secret,
    encrypt_secret,
    generate_secret,
    provisioning_uri,
    qr_code_data_uri,
    verify_code,
)
from app.models.audit import AuditLog
from app.models.personnel import Officer
from app.models.user import User
from tests.conftest import TEST_ADMIN_EMAIL, TEST_ADMIN_PASSWORD
from tests.test_eligibility import _create_officer, _reference
from tests.test_eligibility import _login as _seed_login

API = "/api/v1"


def _next_code(secret: str) -> str:
    """A code from the next step, so it is never a replay of the last one."""
    return pyotp.TOTP(secret).at((current_counter() + 1) * 30)


async def _login(
    client: AsyncClient,
    email: str = TEST_ADMIN_EMAIL,
    password: str = TEST_ADMIN_PASSWORD,
) -> dict[str, Any]:
    response = await client.post(
        f"{API}/auth/login", json={"email": email, "password": password}
    )
    assert response.status_code == 200, response.text
    return response.json()


async def _admin_id(client: AsyncClient) -> UUID:
    response = await client.get(f"{API}/auth/me")
    assert response.status_code == 200
    return UUID(response.json()["id"])


async def _enroll(
    client: AsyncClient,
    email: str = TEST_ADMIN_EMAIL,
    password: str = TEST_ADMIN_PASSWORD,
) -> str:
    await _login(client, email, password)
    setup = await client.post(f"{API}/auth/2fa/setup")
    assert setup.status_code == 200, setup.text
    secret = setup.json()["secret"]
    enable = await client.post(
        f"{API}/auth/2fa/enable", json={"code": pyotp.TOTP(secret).now()}
    )
    assert enable.status_code == 204, enable.text
    return secret


async def test_pt11_01_login_requires_totp_and_blocks_replay(
    client: AsyncClient,
) -> None:
    secret = await _enroll(client)
    await client.post(f"{API}/auth/logout")

    challenge = await _login(client)
    assert challenge["status"] == "2fa_required"
    assert "access_token" not in challenge
    assert challenge["expires_in"] > 0

    wrong = await client.post(
        f"{API}/auth/login/2fa",
        json={"challenge_token": challenge["challenge_token"], "code": "000000"},
    )
    assert wrong.status_code == 401

    code = _next_code(secret)
    accepted = await client.post(
        f"{API}/auth/login/2fa",
        json={"challenge_token": challenge["challenge_token"], "code": code},
    )
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["user"]["email"] == TEST_ADMIN_EMAIL
    assert "ocms_session=" in accepted.headers["set-cookie"].lower()

    await client.post(f"{API}/auth/logout")
    replay_challenge = await _login(client)
    replay = await client.post(
        f"{API}/auth/login/2fa",
        json={"challenge_token": replay_challenge["challenge_token"], "code": code},
    )
    assert replay.status_code == 401
    assert "already been used" in replay.json()["detail"]


async def test_pt11_02_enrollment_returns_qr_without_leaking_the_secret(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession]
) -> None:
    await _login(client)
    setup = await client.post(f"{API}/auth/2fa/setup")
    assert setup.status_code == 200, setup.text
    body = setup.json()
    assert body["secret"]
    assert body["otpauth_uri"].startswith("otpauth://totp/")
    assert body["qr_code"].startswith("data:image/svg+xml;base64,")

    me = await client.get(f"{API}/auth/me")
    assert me.json()["two_factor_enabled"] is False
    assert "totp_secret" not in me.text

    enable = await client.post(
        f"{API}/auth/2fa/enable", json={"code": pyotp.TOTP(body["secret"]).now()}
    )
    assert enable.status_code == 204

    assert (await client.get(f"{API}/auth/me")).json()["two_factor_enabled"] is True
    again = await client.post(f"{API}/auth/2fa/setup")
    assert again.status_code == 409

    async with seeded_factory() as session:
        entry = await session.scalar(
            select(AuditLog).where(AuditLog.action_type == "auth.2fa_enabled")
        )
        assert entry is not None
        stored = await session.scalar(select(User).where(User.email == TEST_ADMIN_EMAIL))
        assert stored is not None and stored.totp_secret is not None
        assert stored.totp_secret != body["secret"]


async def test_pt11_03_disabling_requires_password_and_code(client: AsyncClient) -> None:
    secret = await _enroll(client)

    wrong_password = await client.post(
        f"{API}/auth/2fa/disable",
        json={"password": "NotThePassword1", "code": _next_code(secret)},
    )
    assert wrong_password.status_code == 400

    disabled = await client.post(
        f"{API}/auth/2fa/disable",
        json={"password": TEST_ADMIN_PASSWORD, "code": _next_code(secret)},
    )
    assert disabled.status_code == 204, disabled.text

    await client.post(f"{API}/auth/logout")
    session = await _login(client)
    assert session["user"]["two_factor_enabled"] is False
    assert "access_token" in session


async def test_pt11_04_privileged_roles_must_enrol_before_using_the_api(
    client: AsyncClient,
) -> None:
    settings = get_settings()
    original = settings.two_factor_required_roles
    settings.two_factor_required_roles = "super_admin"
    try:
        session = await _login(client)
        assert session["two_factor_enrollment_required"] is True

        blocked = await client.get(f"{API}/officers?page=1&page_size=5")
        assert blocked.status_code == 403
        assert "Two-factor" in blocked.json()["detail"]

        assert (await client.get(f"{API}/auth/me")).status_code == 200

        setup = await client.post(f"{API}/auth/2fa/setup")
        assert setup.status_code == 200
        secret = setup.json()["secret"]
        enable = await client.post(
            f"{API}/auth/2fa/enable", json={"code": pyotp.TOTP(secret).now()}
        )
        assert enable.status_code == 204

        allowed = await client.get(f"{API}/officers?page=1&page_size=5")
        assert allowed.status_code == 200

        deny = await client.post(
            f"{API}/auth/2fa/disable",
            json={"password": TEST_ADMIN_PASSWORD, "code": _next_code(secret)},
        )
        assert deny.status_code == 409
    finally:
        settings.two_factor_required_roles = original


async def test_pt11_05_session_is_bound_to_the_originating_address(
    client: AsyncClient,
) -> None:
    await _login(client)
    user_id = await _admin_id(client)

    foreign_token, _ = create_access_token(
        user_id, ["super_admin"], ip="203.0.113.9"
    )
    response = await client.get(
        f"{API}/auth/me", headers={"Authorization": f"Bearer {foreign_token}"}
    )
    assert response.status_code == 401
    assert response.headers["x-session-error"] == "session_ip_mismatch"

    same_ip_token, _ = create_access_token(user_id, ["super_admin"], ip="127.0.0.1")
    allowed = await client.get(
        f"{API}/auth/me", headers={"Authorization": f"Bearer {same_ip_token}"}
    )
    assert allowed.status_code == 200


async def test_pt11_06_idle_and_absolute_session_limits(
    client: AsyncClient,
) -> None:
    await _login(client)
    user_id = await _admin_id(client)
    now = datetime.now(UTC)

    idle_token, _ = create_access_token(
        user_id,
        ["super_admin"],
        ip="127.0.0.1",
        issued_at=now - timedelta(minutes=16),
        expires_delta=timedelta(minutes=30),
    )
    idle = await client.get(
        f"{API}/auth/me", headers={"Authorization": f"Bearer {idle_token}"}
    )
    assert idle.status_code == 401
    assert idle.headers["x-session-error"] == "session_idle_expired"

    absolute_token, _ = create_access_token(
        user_id,
        ["super_admin"],
        ip="127.0.0.1",
        started_at=now - timedelta(hours=13),
        issued_at=now,
    )
    absolute = await client.get(
        f"{API}/auth/me", headers={"Authorization": f"Bearer {absolute_token}"}
    )
    assert absolute.status_code == 401
    assert absolute.headers["x-session-error"] == "session_absolute_expired"

    refreshed = await client.post(f"{API}/auth/session/refresh")
    assert refreshed.status_code == 200, refreshed.text
    assert refreshed.json()["idle_timeout_seconds"] == 900
    assert refreshed.json()["expires_in"] == get_settings().access_token_expire_seconds


async def test_pt11_07_session_descriptor_reports_policy(
    client: AsyncClient,
) -> None:
    await _login(client)
    response = await client.get(f"{API}/auth/session")
    assert response.status_code == 200
    body = response.json()
    assert body["idle_timeout_seconds"] == 900
    assert body["ip_binding"] is True
    assert body["two_factor_enabled"] is False
    deadline = datetime.fromisoformat(body["absolute_expires_at"])
    assert deadline > datetime.now(UTC)


async def test_pt11_08_admin_can_reset_a_lost_authenticator(
    client: AsyncClient, make_user
) -> None:
    user = await make_user(email="reset-2fa@ocms.example.com", password="Officer@2026")
    await _enroll(client, "reset-2fa@ocms.example.com", "Officer@2026")

    await _login(client)
    reset = await client.post(f"{API}/admin/users/{user.id}/reset-2fa")
    assert reset.status_code == 204, reset.text

    await client.post(f"{API}/auth/logout")
    session = await _login(client, "reset-2fa@ocms.example.com", "Officer@2026")
    assert "access_token" in session

    forbidden = await client.post(f"{API}/admin/users/{user.id}/reset-2fa")
    assert forbidden.status_code == 403


async def test_pt11_09_soft_delete_removes_access_but_keeps_the_record(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession], make_user
) -> None:
    user = await make_user(email="soft-delete@ocms.example.com", password="Officer@2026")

    signed_in = await _login(client, "soft-delete@ocms.example.com", "Officer@2026")
    officer_token = signed_in["access_token"]
    await _login(client)

    deleted = await client.delete(f"{API}/admin/users/{user.id}")
    assert deleted.status_code == 204
    assert (await client.get(f"{API}/admin/users/{user.id}")).status_code == 404

    listing = await client.get(f"{API}/admin/users?q=soft-delete")
    assert listing.status_code == 200
    assert all(item["id"] != str(user.id) for item in listing.json()["items"])

    stale = await client.get(
        f"{API}/auth/me", headers={"Authorization": f"Bearer {officer_token}"}
    )
    assert stale.status_code == 401

    rejected = await client.post(
        f"{API}/auth/login",
        json={"email": "soft-delete@ocms.example.com", "password": "Officer@2026"},
    )
    assert rejected.status_code == 401

    async with seeded_factory() as session:
        stored = await session.scalar(select(User).where(User.id == user.id))
        assert stored is not None and stored.deleted_at is not None

    restored = await client.post(f"{API}/admin/users/{user.id}/restore")
    assert restored.status_code == 200
    assert restored.json()["is_active"] is True

    async with seeded_factory() as session:
        stored = await session.scalar(select(User).where(User.id == user.id))
        assert stored is not None and stored.deleted_at is None

    await client.post(f"{API}/auth/logout")
    back = await _login(client, "soft-delete@ocms.example.com", "Officer@2026")
    assert "access_token" in back


async def test_pt11_10_officer_reads_hide_soft_deleted_records(
    client: AsyncClient, seeded_factory: async_sessionmaker[AsyncSession]
) -> None:
    await _seed_login(client)
    reference = await _reference(client)
    officer = await _create_officer(client, reference, "N/SD-001")

    async with seeded_factory() as session:
        record = await session.scalar(
            select(Officer).where(Officer.service_number == "N/SD-001")
        )
        assert record is not None
        record.soft_delete()
        await session.commit()

    detail = await client.get(f"{API}/officers/{officer['id']}")
    assert detail.status_code == 404

    listing = await client.get(f"{API}/officers?q=N/SD-001")
    assert listing.status_code == 200
    assert all(item["id"] != officer["id"] for item in listing.json()["items"])


async def test_pt11_11_totp_primitives_encrypt_and_reject_replays() -> None:
    secret = generate_secret()
    ciphertext = encrypt_secret(secret)
    assert ciphertext != secret
    assert decrypt_secret(ciphertext) == secret

    code = pyotp.TOTP(secret).now()
    counter = verify_code(secret, code)
    assert counter == current_counter()

    with pytest.raises(TotpReplayError):
        verify_code(secret, code, last_used_counter=counter)

    uri = provisioning_uri(secret, "officer@ocms.example.com")
    assert uri.startswith("otpauth://totp/")
    assert qr_code_data_uri(uri).startswith("data:image/svg+xml;base64,")


async def test_pt11_12_challenge_tokens_are_address_bound(client: AsyncClient) -> None:
    await _login(client)
    user_id = await _admin_id(client)
    challenge, _ = create_challenge_token(user_id, ip="198.51.100.7")

    response = await client.post(
        f"{API}/auth/login/2fa", json={"challenge_token": challenge, "code": "123456"}
    )
    assert response.status_code == 401
    assert "different network address" in response.json()["detail"]
