"""RBAC seed integrity tests."""

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import selectinload

from app.core.permissions import (
    ALL_PERMISSIONS,
    PERMISSION_CATALOG,
    ROLE_DEFINITIONS,
    PermissionCode,
    RoleCode,
)
from app.db.seed import seed_database
from app.models.rbac import Permission, Role
from app.models.user import User
from tests.conftest import (
    TEST_ADMIN_EMAIL,
    TEST_ADMIN_PASSWORD,
)


async def test_seed_creates_system_roles_and_permissions(
    seeded_factory: async_sessionmaker[AsyncSession],
) -> None:
    async with seeded_factory() as session:
        roles = (await session.scalars(select(Role))).all()
        permissions = (await session.scalars(select(Permission))).all()

    assert len(roles) == len(ROLE_DEFINITIONS) == 7
    assert len(permissions) == len(PERMISSION_CATALOG) == len(ALL_PERMISSIONS)
    assert {role.code for role in roles} == {code.value for code in RoleCode}
    assert all(role.is_system for role in roles)


async def test_super_admin_receives_every_permission(
    seeded_factory: async_sessionmaker[AsyncSession],
) -> None:
    async with seeded_factory() as session:
        role = await session.scalar(
            select(Role).where(Role.code == RoleCode.SUPER_ADMIN.value)
        )
        admin = await session.scalar(
            select(User).where(User.email == TEST_ADMIN_EMAIL)
        )

    assert role is not None
    assert admin is not None
    assert {permission.code for permission in role.permissions} == {
        permission.value for permission in ALL_PERMISSIONS
    }
    assert admin.permission_codes == {permission.value for permission in ALL_PERMISSIONS}

    assert admin.password_hash != TEST_ADMIN_PASSWORD
    assert admin.password_hash.startswith("$argon2")


async def test_course_admin_can_create_nominations(
    seeded_factory: async_sessionmaker[AsyncSession],
) -> None:
    async with seeded_factory() as session:
        role = await session.scalar(
            select(Role).where(Role.code == RoleCode.COURSE_ADMIN.value)
        )

    assert role is not None
    assert PermissionCode.NOMINATIONS_CREATE.value in {
        permission.code for permission in role.permissions
    }


async def test_only_super_admin_role_can_publish_feedback(
    seeded_factory: async_sessionmaker[AsyncSession],
) -> None:
    async with seeded_factory() as session:
        roles = {
            role.code: role
            for role in (
                await session.scalars(
                    select(Role).options(selectinload(Role.permissions))
                )
            ).all()
        }

    publish_permission = PermissionCode.FEEDBACK_PUBLISH.value
    assert publish_permission in {
        permission.code
        for permission in roles[RoleCode.SUPER_ADMIN.value].permissions
    }
    for role_code in (
        RoleCode.COURSE_ADMIN.value,
        RoleCode.TRAINER.value,
        RoleCode.PERSONNEL_ADMIN.value,
        RoleCode.APPROVING_AUTHORITY.value,
        RoleCode.OFFICER.value,
        RoleCode.READ_ONLY.value,
    ):
        assert publish_permission not in {
            permission.code
            for permission in roles[role_code].permissions
        }
    for role_code in (RoleCode.COURSE_ADMIN.value, RoleCode.TRAINER.value):
        assert PermissionCode.FEEDBACK_MANAGE.value in {
            permission.code for permission in roles[role_code].permissions
        }


async def test_seed_is_idempotent(
    seeded_factory: async_sessionmaker[AsyncSession],
) -> None:
    async with seeded_factory() as session:
        summary = await seed_database(
            session,
            admin_email=TEST_ADMIN_EMAIL,
            admin_password=TEST_ADMIN_PASSWORD,
        )
        role_count = await session.scalar(select(func.count()).select_from(Role))
        permission_count = await session.scalar(
            select(func.count()).select_from(Permission)
        )
        user_count = await session.scalar(select(func.count()).select_from(User))

    assert summary.admin_created is False
    assert role_count == 7
    assert permission_count == len(PERMISSION_CATALOG)
    assert user_count == 1


async def test_seed_creates_second_super_admin_once(
    seeded_factory: async_sessionmaker[AsyncSession],
) -> None:
    email = "second-admin@ocms.example.com"
    password = "SecondAdmin@2026"

    async with seeded_factory() as session:
        first_summary = await seed_database(
            session,
            admin_email=TEST_ADMIN_EMAIL,
            admin_password=TEST_ADMIN_PASSWORD,
            second_admin_email=email,
            second_admin_password=password,
        )

    async with seeded_factory() as session:
        second_summary = await seed_database(
            session,
            admin_email=TEST_ADMIN_EMAIL,
            admin_password=TEST_ADMIN_PASSWORD,
            second_admin_email=email,
            second_admin_password=password,
        )
        user = await session.scalar(
            select(User)
            .where(User.email == email)
            .options(selectinload(User.roles))
        )
        user_count = await session.scalar(select(func.count()).select_from(User))

    assert first_summary.second_admin_created is True
    assert second_summary.second_admin_created is False
    assert user is not None
    assert RoleCode.SUPER_ADMIN.value in user.role_codes
    assert user.password_hash.startswith("$argon2")
    assert user_count == 2


async def test_seed_does_not_promote_existing_regular_user(
    seeded_factory: async_sessionmaker[AsyncSession],
) -> None:
    email = "existing-user@ocms.example.com"
    async with seeded_factory() as session:
        role = await session.scalar(
            select(Role)
            .where(Role.code == RoleCode.OFFICER.value)
            .options(selectinload(Role.permissions))
        )
        assert role is not None
        session.add(
            User(
                email=email,
                password_hash="$argon2-test",
                first_name="Existing",
                last_name="User",
                roles=[role],
            )
        )
        await session.commit()

    async with seeded_factory() as session:
        try:
            await seed_database(
                session,
                admin_email=TEST_ADMIN_EMAIL,
                admin_password=TEST_ADMIN_PASSWORD,
                second_admin_email=email,
                second_admin_password="SecondAdmin@2026",
            )
        except ValueError as error:
            assert "non-super-admin" in str(error)
        else:
            raise AssertionError("A regular account must not be promoted.")
