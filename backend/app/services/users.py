"""User administration: accounts, role assignment, and account lifecycle."""

from __future__ import annotations

import uuid

from sqlalchemy import Select, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.permissions import RoleCode
from app.core.security import hash_password
from app.models.personnel import Officer
from app.models.rbac import Role
from app.models.user import User
from app.schemas.user import PasswordReset, UserCreate, UserUpdate
from app.services.audit import log_activity


class UserAdminError(Exception):
    """Base class for user administration errors."""


class UserNotFound(UserAdminError):
    pass


class UserConflict(UserAdminError):
    pass


class UserValidationError(UserAdminError):
    pass


def _user_options():
    return selectinload(User.roles).selectinload(Role.permissions)


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


async def _sync_officer_link(session: AsyncSession, user: User) -> None:
    """Bind an account to the personnel record sharing its service number."""
    officer = None
    if user.service_number:
        officer = await session.scalar(
            select(Officer).where(
                func.upper(Officer.service_number) == user.service_number.upper()
            )
        )
    linked = await session.scalar(
        select(Officer).where(Officer.user_id == user.id)
    )
    if linked is not None and linked is not officer:
        linked.user_id = None
    if officer is not None and officer.user_id in (None, user.id):
        officer.user_id = user.id


def _filtered_query(
    *,
    q: str | None,
    role_code: str | None,
    is_active: bool | None,
) -> Select[tuple[User]]:
    statement = select(User).where(User.deleted_at.is_(None))
    if q:
        for term in q.split():
            pattern = f"%{_escape_like(term)}%"
            statement = statement.where(
                or_(
                    User.email.ilike(pattern, escape="\\"),
                    User.first_name.ilike(pattern, escape="\\"),
                    User.last_name.ilike(pattern, escape="\\"),
                    func.coalesce(User.service_number, "").ilike(
                        pattern, escape="\\"
                    ),
                )
            )
    if role_code:
        statement = statement.where(User.roles.any(Role.code == role_code))
    if is_active is not None:
        statement = statement.where(User.is_active.is_(is_active))
    return statement.order_by(User.last_name, User.first_name, User.email)


async def list_users(
    session: AsyncSession,
    *,
    q: str | None = None,
    role_code: str | None = None,
    is_active: bool | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[User], int, int]:
    statement = _filtered_query(q=q, role_code=role_code, is_active=is_active)
    total = await session.scalar(
        select(func.count()).select_from(statement.order_by(None).subquery())
    )
    total = total or 0
    rows = (
        await session.scalars(
            statement.options(_user_options())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).all()
    pages = (total + page_size - 1) // page_size if total else 0
    return list(rows), total, pages


async def get_user(
    session: AsyncSession, user_id: uuid.UUID, *, include_deleted: bool = False
) -> User:
    statement = select(User).where(User.id == user_id)
    if not include_deleted:
        statement = statement.where(User.deleted_at.is_(None))
    user = await session.scalar(
        statement.options(_user_options()).execution_options(populate_existing=True)
    )
    if user is None:
        raise UserNotFound("User account not found.")
    return user


async def _load_roles(
    session: AsyncSession, role_ids: list[uuid.UUID]
) -> list[Role]:
    roles = (
        await session.scalars(select(Role).where(Role.id.in_(set(role_ids))))
    ).all()
    if len(roles) != len(set(role_ids)):
        raise UserValidationError("One or more selected roles do not exist.")
    order = {role_id: index for index, role_id in enumerate(role_ids)}
    return sorted(roles, key=lambda role: order[role.id])


async def _ensure_unique(
    session: AsyncSession,
    *,
    email: str,
    service_number: str | None,
    exclude_id: uuid.UUID | None = None,
) -> None:
    statement = select(User).where(func.lower(User.email) == email.lower())
    if exclude_id is not None:
        statement = statement.where(User.id != exclude_id)
    if await session.scalar(statement) is not None:
        raise UserConflict("A user with this email address already exists.")

    if service_number:
        number_statement = select(User).where(
            User.service_number == service_number
        )
        if exclude_id is not None:
            number_statement = number_statement.where(User.id != exclude_id)
        if await session.scalar(number_statement) is not None:
            raise UserConflict(
                "A user with this service number already exists."
            )


async def _is_active_super_admin(user: User) -> bool:
    return user.is_active and RoleCode.SUPER_ADMIN.value in user.role_codes


async def _ensure_super_admin_survives(
    session: AsyncSession, user: User
) -> None:
    if not await _is_active_super_admin(user):
        return
    remaining = await session.scalar(
        select(func.count(func.distinct(User.id)))
        .select_from(User)
        .join(User.roles)
        .where(
            Role.code == RoleCode.SUPER_ADMIN.value,
            User.is_active.is_(True),
            User.deleted_at.is_(None),
            User.id != user.id,
        )
    )
    if not remaining:
        raise UserConflict(
            "At least one active Super Administrator must remain on the system."
        )


async def create_user(
    session: AsyncSession, payload: UserCreate, *, actor: User | None = None
) -> User:
    email = str(payload.email).lower()
    await _ensure_unique(
        session, email=email, service_number=payload.service_number
    )
    roles = await _load_roles(session, payload.role_ids)

    user = User(
        email=email,
        password_hash=hash_password(payload.password),
        first_name=payload.first_name,
        last_name=payload.last_name,
        rank=payload.rank,
        service_number=payload.service_number,
        phone=payload.phone,
        is_active=True,
    )
    user.roles = roles
    session.add(user)
    if actor is not None:
        log_activity(
            session,
            actor=actor,
            action_type="user.created",
            target_entity=f"User · {user.email}",
            description=(
                f"{actor.full_name} created the account for {user.full_name} "
                f"({user.email}) with role(s): "
                f"{', '.join(role.name for role in roles) or 'none'}."
            ),
        )
    try:
        await session.flush()
        await _sync_officer_link(session, user)
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise UserConflict(
            "A user with this email address or service number already exists."
        ) from exc
    return await get_user(session, user.id)


async def update_user(
    session: AsyncSession,
    user: User,
    payload: UserUpdate,
    *,
    actor: User,
) -> User:
    data = payload.model_dump(exclude_unset=True)
    role_ids = data.pop("role_ids", None)
    is_active = data.pop("is_active", None)
    changed_fields = sorted(data)
    if role_ids is not None:
        changed_fields.append("roles")
    if is_active is not None and is_active != user.is_active:
        changed_fields.append("activation")

    if data.get("email") is None and "email" in data:
        raise UserValidationError("Email address cannot be cleared.")
    if data.get("first_name") is None and "first_name" in data:
        raise UserValidationError("First name cannot be cleared.")
    if data.get("last_name") is None and "last_name" in data:
        raise UserValidationError("Surname cannot be cleared.")

    email_changed = "email" in data and data["email"] != user.email
    if email_changed or "service_number" in data:
        await _ensure_unique(
            session,
            email=data.get("email", user.email),
            service_number=data.get("service_number", user.service_number),
            exclude_id=user.id,
        )

    for field, value in data.items():
        setattr(user, field, value)

    if role_ids is not None:
        roles = await _load_roles(session, role_ids)
        loses_super_admin = (
            RoleCode.SUPER_ADMIN.value in user.role_codes
            and RoleCode.SUPER_ADMIN.value
            not in {role.code for role in roles}
        )
        if loses_super_admin:
            await _ensure_super_admin_survives(session, user)
        user.roles = roles

    if is_active is not None and is_active != user.is_active:
        if is_active is False:
            if user.id == actor.id:
                raise UserConflict("You cannot deactivate your own account.")
            await _ensure_super_admin_survives(session, user)
        user.is_active = is_active

    log_activity(
        session,
        actor=actor,
        action_type="user.updated",
        target_entity=f"User · {user.email}",
        description=(
            f"{actor.full_name} updated the account for {user.full_name} "
            f"({user.email}). Changed: "
            f"{', '.join(changed_fields) or 'no stored fields'}. "
            f"Roles: {', '.join(role.name for role in user.roles) or 'none'}; "
            f"{'active' if user.is_active else 'inactive'}."
        ),
    )

    try:
        if "service_number" in data:
            await _sync_officer_link(session, user)
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise UserConflict(
            "A user with this email address or service number already exists."
        ) from exc
    return await get_user(session, user.id)


async def reset_password(
    session: AsyncSession,
    user: User,
    payload: PasswordReset,
    *,
    actor: User | None = None,
) -> User:
    user.password_hash = hash_password(payload.new_password)
    if actor is not None:
        log_activity(
            session,
            actor=actor,
            action_type="user.password_reset",
            target_entity=f"User · {user.email}",
            description=(
                f"{actor.full_name} reset the password for {user.full_name} "
                f"({user.email})."
            ),
        )
    await session.commit()
    return await get_user(session, user.id)


async def soft_delete_user(
    session: AsyncSession, user: User, *, actor: User
) -> User:
    """Remove an account from every read path without erasing its history."""
    if user.deleted_at is not None:
        return user
    if user.id == actor.id:
        raise UserConflict("You cannot delete your own account.")
    await _ensure_super_admin_survives(session, user)
    user.soft_delete()
    user.is_active = False
    log_activity(
        session,
        actor=actor,
        action_type="user.deleted",
        target_entity=f"User · {user.email}",
        description=(
            f"{actor.full_name} deleted the account for {user.full_name} "
            f"({user.email}). The record is retained and can be restored."
        ),
    )
    await session.commit()
    return user


async def restore_user(
    session: AsyncSession, user: User, *, actor: User
) -> User:
    if user.deleted_at is None:
        raise UserConflict("This account is not deleted.")
    user.restore()
    user.is_active = True
    log_activity(
        session,
        actor=actor,
        action_type="user.restored",
        target_entity=f"User · {user.email}",
        description=(
            f"{actor.full_name} restored the account for {user.full_name} "
            f"({user.email})."
        ),
    )
    await session.commit()
    return await get_user(session, user.id)
