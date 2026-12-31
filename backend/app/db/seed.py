"""Idempotent RBAC and bootstrap administrator seed.

Run from the backend directory: python -m app.db.seed
"""

import asyncio
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.permissions import (
    PERMISSION_CATALOG,
    ROLE_DEFINITIONS,
    RoleCode,
)
from app.core.security import hash_password
from app.db.course_seed import seed_course_catalogue
from app.db.progression_seed import seed_progression_rules
from app.db.reference import seed_reference_data
from app.db.session import SessionLocal, engine
from app.models.rbac import Permission, Role
from app.models.settings import SystemSettings
from app.models.user import User
from app.schemas.user import validate_password_strength


@dataclass(frozen=True, slots=True)
class SeedSummary:
    roles: int
    permissions: int
    ranks: int
    corps: int
    departments: int
    units: int
    officer_types: int
    course_categories: int
    courses: int
    courses_created: int
    progression_rules: int
    admin_created: bool
    admin_email: str
    second_admin_created: bool
    second_admin_email: str | None


async def seed_database(
    session: AsyncSession,
    *,
    admin_email: str | None = None,
    admin_password: str | None = None,
    admin_first_name: str | None = None,
    admin_last_name: str | None = None,
    admin_rank: str | None = None,
    second_admin_email: str | None = None,
    second_admin_password: str | None = None,
) -> SeedSummary:
    settings = get_settings()

    existing_permissions = {
        permission.code: permission
        for permission in (await session.scalars(select(Permission))).all()
    }
    for definition in PERMISSION_CATALOG:
        permission = existing_permissions.get(definition.code.value)
        if permission is None:
            permission = Permission(code=definition.code.value)
            session.add(permission)
        permission.name = definition.name
        permission.group_name = definition.group
        permission.description = definition.description

    await session.flush()

    permissions_by_code: dict[str, Permission] = {
        permission.code: permission
        for permission in (await session.scalars(select(Permission))).all()
    }

    existing_roles = {
        role.code: role
        for role in (
            await session.scalars(select(Role).options(selectinload(Role.permissions)))
        ).all()
    }
    roles_by_code: dict[str, Role] = dict(existing_roles)
    for role_code, definition in ROLE_DEFINITIONS.items():
        role = roles_by_code.get(role_code.value)
        if role is None:
            role = Role(code=role_code.value)
            roles_by_code[role_code.value] = role
            session.add(role)
        role.name = definition.name
        role.description = definition.description
        role.is_system = True
        role.permissions = [
            permissions_by_code[permission.value]
            for permission in sorted(definition.permissions, key=lambda p: p.value)
        ]

    await session.flush()

    reference = await seed_reference_data(session)
    catalogue = await seed_course_catalogue(session)
    progression_rules = await seed_progression_rules(session)

    email = (admin_email or str(settings.seed_super_admin_email)).strip().lower()
    existing_admin = await session.scalar(select(User).where(func.lower(User.email) == email))
    admin_created = existing_admin is None
    if existing_admin is None:
        admin = User(
            email=email,
            password_hash=hash_password(admin_password or settings.seed_super_admin_password),
            first_name=admin_first_name or settings.seed_super_admin_first_name,
            last_name=admin_last_name or settings.seed_super_admin_last_name,
            rank=admin_rank or settings.seed_super_admin_rank,
            is_active=True,
        )
        admin.roles = [roles_by_code[RoleCode.SUPER_ADMIN.value]]
        session.add(admin)

    configured_second_email = (
        second_admin_email
        if second_admin_email is not None
        else (
            str(settings.seed_second_super_admin_email)
            if settings.seed_second_super_admin_email is not None
            else None
        )
    )
    configured_second_password = (
        second_admin_password
        if second_admin_password is not None
        else (
            settings.seed_second_super_admin_password.get_secret_value()
            if settings.seed_second_super_admin_password is not None
            else None
        )
    )
    if (configured_second_email is None) != (
        configured_second_password is None
    ):
        raise ValueError(
            "Configure both second super administrator email and password."
        )

    second_admin_created = False
    normalised_second_email = (
        configured_second_email.strip().lower()
        if configured_second_email is not None
        else None
    )
    if normalised_second_email is not None:
        if normalised_second_email == email:
            raise ValueError(
                "The second super administrator must use a different email."
            )
        assert configured_second_password is not None
        password = validate_password_strength(configured_second_password)
        existing_second_admin = await session.scalar(
            select(User)
            .where(func.lower(User.email) == normalised_second_email)
            .options(selectinload(User.roles))
        )
        if existing_second_admin is not None:
            if RoleCode.SUPER_ADMIN.value not in existing_second_admin.role_codes:
                raise ValueError(
                    "The second super administrator email already belongs to "
                    "a non-super-admin account."
                )
            if not existing_second_admin.is_active:
                raise ValueError(
                    "The configured second super administrator account is inactive."
                )
        else:
            second_admin = User(
                email=normalised_second_email,
                password_hash=hash_password(password),
                first_name="Second",
                last_name="Administrator",
                rank=settings.seed_super_admin_rank,
                is_active=True,
            )
            second_admin.roles = [roles_by_code[RoleCode.SUPER_ADMIN.value]]
            session.add(second_admin)
            second_admin_created = True

    if await session.get(SystemSettings, 1) is None:
        session.add(
            SystemSettings(
                id=1,
                feedback_link_expire_hours=settings.feedback_link_expire_hours,
            )
        )

    await session.commit()
    return SeedSummary(
        roles=len(ROLE_DEFINITIONS),
        permissions=len(PERMISSION_CATALOG),
        ranks=reference.ranks,
        corps=reference.corps,
        departments=reference.departments,
        units=reference.units,
        officer_types=reference.officer_types,
        course_categories=catalogue.categories,
        courses=catalogue.courses,
        courses_created=catalogue.created,
        progression_rules=progression_rules,
        admin_created=admin_created,
        admin_email=email,
        second_admin_created=second_admin_created,
        second_admin_email=normalised_second_email,
    )


async def main() -> None:
    try:
        async with SessionLocal() as session:
            summary = await seed_database(session)
    except SQLAlchemyError as exc:
        print(f"Seed failed: {exc}")
        print("Ensure PostgreSQL is running and `alembic upgrade head` has completed.")
        raise SystemExit(1) from exc
    finally:
        await engine.dispose()

    print(
        "Seed complete: "
        f"{summary.roles} roles, {summary.permissions} permissions, "
        f"{summary.ranks} ranks, {summary.corps} corps, "
        f"{summary.departments} departments, {summary.units} units, "
        f"{summary.officer_types} officer types, "
        f"{summary.course_categories} course categories, "
        f"{summary.courses} legacy courses "
        f"({summary.courses_created} created this run), "
        f"{summary.progression_rules} progression rules."
    )
    if summary.admin_created:
        print(f"Super administrator created: {summary.admin_email}")
    else:
        print(f"Super administrator already exists: {summary.admin_email}")
    if summary.second_admin_email is not None:
        state = "created" if summary.second_admin_created else "already exists"
        print(f"Second super administrator {state}: {summary.second_admin_email}")


if __name__ == "__main__":
    asyncio.run(main())
