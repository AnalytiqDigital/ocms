"""Settings workspace persistence, permissions, and integration tests."""

from datetime import UTC, datetime

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.models.settings import SystemSettings
from tests.test_assessments import (
    _assign,
    _complete,
    _officer_client,
    _prepare,
)
from tests.test_nominations import _login, _reference


async def test_settings_apply_feedback_defaults_to_new_requests(
    client: AsyncClient,
    seeded_factory: async_sessionmaker[AsyncSession],
) -> None:
    await _login(client)
    current = await client.get("/api/v1/settings")
    assert current.status_code == 200, current.text
    settings = current.json()
    payload = {
        key: settings[key]
        for key in (
            "organization_name",
            "contact_email",
            "contact_phone",
            "feedback_link_expire_hours",
            "feedback_default_instructions",
            "feedback_default_questions",
        )
    }
    payload["feedback_link_expire_hours"] = 6
    payload["feedback_default_instructions"] = "Tell us what you learned."
    payload["feedback_default_questions"] = [
        {
            "id": "application",
            "prompt": "What will you apply from this course?",
            "type": "text",
            "required": True,
            "scale_min": 1,
            "scale_max": 5,
            "options": [],
        }
    ]

    updated = await client.put("/api/v1/settings", json=payload)
    assert updated.status_code == 200, updated.text
    assert updated.json()["feedback_link_expire_hours"] == 6

    reference = await _reference(client)
    course, officers = await _prepare(client, seeded_factory, reference)
    attendance = await _assign(client, course, officers[0])
    completed = await _complete(client, attendance["id"])
    expiry = datetime.fromisoformat(completed["feedback"]["expires_at"])
    if expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=UTC)
    remaining = expiry - datetime.now(UTC)
    assert 5 * 60 * 60 < remaining.total_seconds() <= 6 * 60 * 60

    async with _officer_client(seeded_factory, officers[0]) as participant:
        form = await participant.get(
            f"/api/v1/feedback/mine/{completed['feedback']['request_id']}"
        )
    assert form.status_code == 200, form.text
    assert form.json()["instructions"] == "Tell us what you learned."
    assert [question["id"] for question in form.json()["questions"]] == [
        "application"
    ]

    async with seeded_factory() as session:
        stored = await session.get(SystemSettings, 1)
        assert stored is not None
        assert stored.organization_name == payload["organization_name"]


async def test_settings_write_requires_manage_permission(
    client: AsyncClient,
    make_user,
) -> None:
    await make_user(
        email="settings-reader@ocms.example.com",
        password="SettingsReader@2026",
        role_code="officer",
    )
    login = await client.post(
        "/api/v1/auth/login",
        json={
            "email": "settings-reader@ocms.example.com",
            "password": "SettingsReader@2026",
        },
    )
    assert login.status_code == 200

    response = await client.put(
        "/api/v1/settings",
        json={
            "organization_name": "Unauthorized edit",
            "contact_email": None,
            "contact_phone": None,
            "feedback_link_expire_hours": 168,
            "feedback_default_instructions": "",
            "feedback_default_questions": [
                {
                    "id": "question",
                    "prompt": "What did you learn?",
                    "type": "text",
                    "required": False,
                    "scale_min": 1,
                    "scale_max": 5,
                    "options": [],
                }
            ],
        },
    )
    assert response.status_code == 403


async def test_smtp_status_never_returns_environment_credentials(
    client: AsyncClient,
    monkeypatch,
) -> None:
    import app.api.v1.settings as settings_api

    await _login(client)
    config = Settings(
        smtp_host="mail.example.org",
        smtp_username="private-user",
        smtp_password="private-password",
        smtp_from_email="noreply@example.org",
    )
    monkeypatch.setattr(settings_api, "get_settings", lambda: config)

    response = await client.get("/api/v1/settings/integrations/smtp")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["configured"] is True
    assert body["host"] == "mail.example.org"
    assert "private-user" not in response.text
    assert "private-password" not in response.text
