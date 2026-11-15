"""Phase 1 user management tests (PT-1.13 - PT-1.17).

Traceability:
PT-1.13 user listing, search, filters, pagination, roles, and the permission
catalogue; PT-1.14 account creation with role assignment and password policy;
PT-1.15 profile and role updates, activation lifecycle, self-lockout and
last-super-administrator guards; PT-1.16 password reset; PT-1.17 access control
for administrative endpoints.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from typing import Any

import pytest
from httpx import AsyncClient

from tests.conftest import TEST_ADMIN_EMAIL, TEST_ADMIN_PASSWORD


async def _login(
    client: AsyncClient,
    email: str = TEST_ADMIN_EMAIL,
    password: str = TEST_ADMIN_PASSWORD,
) -> Any:
    return await client.post(
        "/api/v1/auth/login", json={"email": email, "password": password}
    )


async def _role_ids(client: AsyncClient) -> dict[str, str]:
    response = await client.get("/api/v1/admin/roles")
    assert response.status_code == 200, response.text
    return {role["code"]: role["id"] for role in response.json()}


async def _create_user(
    client: AsyncClient,
    role_ids: dict[str, str],
    *,
    email: str,
    password: str = "Officer@2026",
    role: str = "officer",
    **overrides: Any,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "email": email,
        "password": password,
        "first_name": "Managed",
        "last_name": "Account",
        "rank": "Captain",
        "role_ids": [role_ids[role]],
    }
    payload.update(overrides)
    response = await client.post("/api/v1/admin/users", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


async def test_pt1_13_user_listing_filters_and_permission_catalogue(
    client: AsyncClient,
) -> None:
    await _login(client)
    roles = await _role_ids(client)

    listing = await client.get("/api/v1/admin/users")
    assert listing.status_code == 200, listing.text
    body = listing.json()
    assert body["total"] == 1
    assert body["items"][0]["email"] == TEST_ADMIN_EMAIL
    assert body["items"][0]["roles"][0]["code"] == "super_admin"
    assert "users:manage" in body["items"][0]["permissions"]

    await _create_user(
        client, roles, email="search.officer@ocms.example.com", role="officer"
    )
    await _create_user(
        client, roles, email="search.trainer@ocms.example.com", role="trainer"
    )

    by_term = await client.get("/api/v1/admin/users", params={"q": "trainer"})
    assert by_term.status_code == 200, by_term.text
    assert by_term.json()["total"] == 1
    assert by_term.json()["items"][0]["email"] == "search.trainer@ocms.example.com"

    by_role = await client.get("/api/v1/admin/users", params={"role": "officer"})
    assert by_role.json()["total"] == 1

    inactive = await client.get("/api/v1/admin/users", params={"is_active": False})
    assert inactive.json()["total"] == 0

    paged = await client.get(
        "/api/v1/admin/users", params={"page_size": 2, "page": 2}
    )
    assert paged.status_code == 200
    assert paged.json()["pages"] == 2
    assert len(paged.json()["items"]) == 1

    catalogue = await client.get("/api/v1/admin/permissions")
    assert catalogue.status_code == 200, catalogue.text
    entries = catalogue.json()
    codes = {entry["code"] for entry in entries}
    assert {"users:read", "users:manage", "roles:manage", "audit:read"} <= codes
    assert {"Personnel", "System"} <= {entry["group_name"] for entry in entries}
    assert [entry["group_name"] for entry in entries] == sorted(
        entry["group_name"] for entry in entries
    )

    role_list = await client.get("/api/v1/admin/roles")
    assert len(role_list.json()) == 7


async def test_pt1_14_create_user_with_roles_and_password_policy(
    client: AsyncClient,
) -> None:
    await _login(client)
    roles = await _role_ids(client)

    created = await _create_user(
        client,
        roles,
        email="Personnel.Admin@ocms.example.com",
        password="Personnel@2026",
        role="personnel_admin",
        first_name="  Personnel ",
        last_name=" Administrator ",
        service_number="n/77777",
        phone="  ",
    )
    assert created["email"] == "personnel.admin@ocms.example.com"
    assert created["full_name"] == "Personnel Administrator"
    assert created["service_number"] == "N/77777"
    assert created["phone"] is None
    assert created["is_active"] is True
    assert [role["code"] for role in created["roles"]] == ["personnel_admin"]
    assert "officers:write" in created["permissions"]
    assert "users:manage" not in created["permissions"]
    assert "password" not in created
    assert "password_hash" not in created

    login = await _login(
        client, "personnel.admin@ocms.example.com", "Personnel@2026"
    )
    assert login.status_code == 200, login.text
    assert login.json()["user"]["service_number"] == "N/77777"

    await _login(client)

    duplicate = await client.post(
        "/api/v1/admin/users",
        json={
            "email": "PERSONNEL.ADMIN@ocms.example.com",
            "password": "Personnel@2026",
            "first_name": "Duplicate",
            "last_name": "Account",
            "role_ids": [roles["officer"]],
        },
    )
    assert duplicate.status_code == 409
    assert "email" in duplicate.json()["detail"].lower()

    short_password = await client.post(
        "/api/v1/admin/users",
        json={
            "email": "short@ocms.example.com",
            "password": "Ab1",
            "first_name": "Short",
            "last_name": "Password",
            "role_ids": [roles["officer"]],
        },
    )
    assert short_password.status_code == 422

    letters_only = await client.post(
        "/api/v1/admin/users",
        json={
            "email": "letters@ocms.example.com",
            "password": "OnlyLettersPassword",
            "first_name": "Letters",
            "last_name": "Only",
            "role_ids": [roles["officer"]],
        },
    )
    assert letters_only.status_code == 422

    unknown_role = await client.post(
        "/api/v1/admin/users",
        json={
            "email": "unknown-role@ocms.example.com",
            "password": "Officer@2026",
            "first_name": "Unknown",
            "last_name": "Role",
            "role_ids": [str(uuid.uuid4())],
        },
    )
    assert unknown_role.status_code == 422
    assert "roles" in unknown_role.json()["detail"].lower()

    no_roles = await client.post(
        "/api/v1/admin/users",
        json={
            "email": "no-role@ocms.example.com",
            "password": "Officer@2026",
            "first_name": "No",
            "last_name": "Roles",
            "role_ids": [],
        },
    )
    assert no_roles.status_code == 422


async def test_pt1_15_update_roles_and_activation_guards(
    client: AsyncClient,
) -> None:
    await _login(client)
    roles = await _role_ids(client)
    user = await _create_user(
        client, roles, email="moving.user@ocms.example.com"
    )

    updated = await client.patch(
        f"/api/v1/admin/users/{user['id']}",
        json={
            "first_name": "Moved",
            "rank": "Major",
            "service_number": "N/88888",
            "role_ids": [roles["trainer"]],
        },
    )
    assert updated.status_code == 200, updated.text
    body = updated.json()
    assert body["first_name"] == "Moved"
    assert body["rank"] == "Major"
    assert body["service_number"] == "N/88888"
    assert [role["code"] for role in body["roles"]] == ["trainer"]
    assert "attendance:manage" in body["permissions"]

    login = await _login(client, "moving.user@ocms.example.com", "Officer@2026")
    assert login.status_code == 200
    assert login.json()["user"]["roles"][0]["code"] == "trainer"

    await _login(client)

    deactivated = await client.patch(
        f"/api/v1/admin/users/{user['id']}", json={"is_active": False}
    )
    assert deactivated.status_code == 200, deactivated.text
    assert deactivated.json()["is_active"] is False
    assert (
        await _login(client, "moving.user@ocms.example.com", "Officer@2026")
    ).status_code == 401

    reactivated = await client.patch(
        f"/api/v1/admin/users/{user['id']}", json={"is_active": True}
    )
    assert reactivated.status_code == 200
    assert reactivated.json()["is_active"] is True
    assert (
        await _login(client, "moving.user@ocms.example.com", "Officer@2026")
    ).status_code == 200

    await _login(client)

    me = await client.get("/api/v1/auth/me")
    self_deactivate = await client.patch(
        f"/api/v1/admin/users/{me.json()['id']}", json={"is_active": False}
    )
    assert self_deactivate.status_code == 409
    assert "own account" in self_deactivate.json()["detail"].lower()
    self_delete = await client.delete(f"/api/v1/admin/users/{me.json()['id']}")
    assert self_delete.status_code == 409

    missing = await client.get(
        "/api/v1/admin/users/00000000-0000-0000-0000-000000000000"
    )
    assert missing.status_code == 404

    second_admin = await _create_user(
        client,
        roles,
        email="second.super@ocms.example.com",
        password="SecondAdmin@2026",
        role="super_admin",
    )
    demoted = await client.patch(
        f"/api/v1/admin/users/{me.json()['id']}",
        json={"role_ids": [roles["officer"]]},
    )
    assert demoted.status_code == 200, demoted.text

    await _login(client, "second.super@ocms.example.com", "SecondAdmin@2026")
    last_admin = await client.patch(
        f"/api/v1/admin/users/{second_admin['id']}",
        json={"role_ids": [roles["officer"]]},
    )
    assert last_admin.status_code == 409
    assert "super administrator" in last_admin.json()["detail"].lower()

    deleted = await client.delete(
        "/api/v1/admin/users/00000000-0000-0000-0000-000000000000"
    )
    assert deleted.status_code == 404


async def test_pt1_16_admin_password_reset(client: AsyncClient) -> None:
    await _login(client)
    roles = await _role_ids(client)
    user = await _create_user(
        client,
        roles,
        email="reset.user@ocms.example.com",
        password="Original@2026",
    )

    assert (
        await _login(client, "reset.user@ocms.example.com", "Original@2026")
    ).status_code == 200

    await _login(client)

    weak = await client.post(
        f"/api/v1/admin/users/{user['id']}/reset-password",
        json={"new_password": "short"},
    )
    assert weak.status_code == 422

    reset = await client.post(
        f"/api/v1/admin/users/{user['id']}/reset-password",
        json={"new_password": "Replacement2027"},
    )
    assert reset.status_code == 200, reset.text
    assert reset.json()["email"] == "reset.user@ocms.example.com"

    assert (
        await _login(client, "reset.user@ocms.example.com", "Original@2026")
    ).status_code == 401
    assert (
        await _login(client, "reset.user@ocms.example.com", "Replacement2027")
    ).status_code == 200

    await _login(client)

    missing = await client.post(
        "/api/v1/admin/users/00000000-0000-0000-0000-000000000000/reset-password",
        json={"new_password": "Replacement2027"},
    )
    assert missing.status_code == 404


@pytest.mark.parametrize(
    ("role_code", "password"),
    [("course_admin", "Course@2026"), ("read_only", "ReadOnly@2026")],
)
async def test_pt1_17_user_management_requires_user_permissions(
    client: AsyncClient,
    make_user: Callable[..., object],
    role_code: str,
    password: str,
) -> None:
    email = f"{role_code.replace('_', '-')}-users@ocms.example.com"
    await make_user(email=email, password=password, role_code=role_code)

    login = await _login(client, email, password)
    assert login.status_code == 200, login.text
    assert "users:read" not in login.json()["user"]["permissions"]

    assert (await client.get("/api/v1/admin/users")).status_code == 403
    assert (await client.get("/api/v1/admin/permissions")).status_code == 403
    assert (
        await client.post(
            "/api/v1/admin/users",
            json={
                "email": "blocked@ocms.example.com",
                "password": "Officer@2026",
                "first_name": "Blocked",
                "last_name": "Account",
                "role_ids": [str(uuid.uuid4())],
            },
        )
    ).status_code == 403
    assert (
        await client.patch(
            f"/api/v1/admin/users/{uuid.uuid4()}", json={"first_name": "No"}
        )
    ).status_code == 403
    assert (
        await client.delete(f"/api/v1/admin/users/{uuid.uuid4()}")
    ).status_code == 403

    await client.post("/api/v1/auth/logout")

    anonymous = await client.get("/api/v1/admin/users")
    assert anonymous.status_code == 401
