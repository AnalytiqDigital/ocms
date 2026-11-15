"""Administration endpoints: roles, permissions, and user accounts."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import require_any_permission, require_permissions
from app.core.permissions import PermissionCode
from app.db.session import get_db
from app.models.rbac import Permission, Role
from app.models.user import User
from app.schemas.role import PermissionRead, RoleRead
from app.schemas.user import (
    PasswordReset,
    UserCreate,
    UserListResponse,
    UserRead,
    UserUpdate,
)
from app.services import two_factor as two_factor_service
from app.services.users import (
    create_user,
    get_user,
    list_users,
    reset_password,
    restore_user,
    soft_delete_user,
    update_user,
)

router = APIRouter(prefix="/admin", tags=["Administration"])

_users_read = require_permissions(PermissionCode.USERS_READ)
_users_manage = require_permissions(PermissionCode.USERS_MANAGE)
_roles_or_users_read = require_any_permission(
    PermissionCode.ROLES_MANAGE, PermissionCode.USERS_READ
)


@router.get(
    "/roles",
    response_model=list[RoleRead],
    summary="List roles and their permission grants",
)
async def list_roles(
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(_roles_or_users_read)],
) -> list[Role]:
    result = await session.execute(
        select(Role).options(selectinload(Role.permissions)).order_by(Role.name)
    )
    return list(result.scalars().unique().all())


@router.get(
    "/permissions",
    response_model=list[PermissionRead],
    summary="List the permission catalogue available to roles",
)
async def list_permissions(
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(_users_read)],
) -> list[Permission]:
    result = await session.scalars(
        select(Permission).order_by(Permission.group_name, Permission.name)
    )
    return list(result.all())


@router.get(
    "/users",
    response_model=UserListResponse,
    summary="Search and filter user accounts",
)
async def read_users(
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(_users_read)],
    q: Annotated[str | None, Query(max_length=120)] = None,
    role: Annotated[str | None, Query(max_length=50)] = None,
    is_active: bool | None = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> UserListResponse:
    users, total, pages = await list_users(
        session,
        q=q.strip() if q else None,
        role_code=role,
        is_active=is_active,
        page=page,
        page_size=page_size,
    )
    return UserListResponse(
        items=[UserRead.model_validate(user) for user in users],
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
    )


@router.post(
    "/users",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a user account and assign roles",
)
async def create_user_account(
    payload: UserCreate,
    session: Annotated[AsyncSession, Depends(get_db)],
    actor: Annotated[User, Depends(_users_manage)],
) -> User:
    return await create_user(session, payload, actor=actor)


@router.get(
    "/users/{user_id}",
    response_model=UserRead,
    summary="Read a user account and its access grants",
)
async def read_user(
    user_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(_users_read)],
) -> User:
    return await get_user(session, user_id)


@router.patch(
    "/users/{user_id}",
    response_model=UserRead,
    summary="Update a user account, roles, or activation state",
)
async def update_user_account(
    user_id: uuid.UUID,
    payload: UserUpdate,
    session: Annotated[AsyncSession, Depends(get_db)],
    actor: Annotated[User, Depends(_users_manage)],
) -> User:
    user = await get_user(session, user_id)
    return await update_user(session, user, payload, actor=actor)


@router.post(
    "/users/{user_id}/reset-password",
    response_model=UserRead,
    summary="Reset a user account password",
)
async def reset_user_password(
    user_id: uuid.UUID,
    payload: PasswordReset,
    session: Annotated[AsyncSession, Depends(get_db)],
    actor: Annotated[User, Depends(_users_manage)],
) -> User:
    user = await get_user(session, user_id)
    return await reset_password(session, user, payload, actor=actor)


@router.delete(
    "/users/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Soft-delete a user account, retaining its history",
)
async def delete_user_account(
    user_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db)],
    actor: Annotated[User, Depends(_users_manage)],
) -> None:
    user = await get_user(session, user_id)
    await soft_delete_user(session, user, actor=actor)


@router.post(
    "/users/{user_id}/restore",
    response_model=UserRead,
    summary="Restore a soft-deleted user account",
)
async def restore_user_account(
    user_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db)],
    actor: Annotated[User, Depends(_users_manage)],
) -> User:
    user = await get_user(session, user_id, include_deleted=True)
    return await restore_user(session, user, actor=actor)


@router.post(
    "/users/{user_id}/reset-2fa",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Clear a user's authenticator so they can enrol a new device",
)
async def reset_user_two_factor(
    user_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db)],
    actor: Annotated[User, Depends(_users_manage)],
) -> None:
    user = await get_user(session, user_id)
    await two_factor_service.reset_for_user(session, user, actor=actor)
