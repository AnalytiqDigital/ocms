"""Dashboard summary endpoint."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permissions
from app.core.permissions import PermissionCode
from app.db.session import get_db
from app.models.user import User
from app.schemas.dashboard import DashboardSummary
from app.services.dashboard import dashboard_summary

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])

_view = require_permissions(PermissionCode.DASHBOARD_VIEW)


@router.get(
    "/summary",
    response_model=DashboardSummary,
    summary="Read upcoming course and eligible officer counters",
)
async def read_dashboard_summary(
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(_view)],
) -> DashboardSummary:
    return await dashboard_summary(session)
