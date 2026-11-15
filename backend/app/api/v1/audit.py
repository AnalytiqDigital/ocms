"""System activity audit log endpoints and exports."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permissions
from app.core.permissions import PermissionCode
from app.db.session import get_db
from app.models.user import User
from app.schemas.audit import AuditActionTypeRead, AuditLogListResponse, AuditLogRead
from app.services.audit import (
    AUDIT_CSV_HEADERS,
    AuditFilters,
    action_type_counts,
    audit_csv,
    audit_table_rows,
    export_audit_logs,
    list_audit_logs,
)
from app.services.pdf import render_table_pdf

router = APIRouter(prefix="/audit-logs", tags=["System activity"])

_read = require_permissions(PermissionCode.AUDIT_READ)
_export = require_permissions(PermissionCode.AUDIT_READ, PermissionCode.REPORTS_EXPORT)

EXPORT_LIMIT = 5000


def _filters(
    *,
    q: str | None,
    action_type: str | None,
    user_id: uuid.UUID | None,
    date_from: date | None,
    date_to: date | None,
) -> AuditFilters:
    return AuditFilters(
        q=q.strip() if q else None,
        action_type=action_type.strip() if action_type else None,
        user_id=user_id,
        date_from=date_from,
        date_to=date_to,
    )


@router.get(
    "",
    response_model=AuditLogListResponse,
    summary="List system activity in reverse chronological order",
)
async def read_audit_logs(
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(_read)],
    q: Annotated[str | None, Query(max_length=160)] = None,
    action_type: Annotated[str | None, Query(max_length=60)] = None,
    user_id: uuid.UUID | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> AuditLogListResponse:
    rows, total, pages = await list_audit_logs(
        session,
        _filters(
            q=q,
            action_type=action_type,
            user_id=user_id,
            date_from=date_from,
            date_to=date_to,
        ),
        page=page,
        page_size=page_size,
    )
    return AuditLogListResponse(
        items=[AuditLogRead.model_validate(row) for row in rows],
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
    )


@router.get(
    "/action-types",
    response_model=list[AuditActionTypeRead],
    summary="List the action types present in the audit trail",
)
async def read_action_types(
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(_read)],
) -> list[AuditActionTypeRead]:
    return [
        AuditActionTypeRead(action_type=action_type, count=count)
        for action_type, count in await action_type_counts(session)
    ]


@router.get(
    "/export",
    summary="Export the filtered audit trail as CSV or PDF",
    response_class=Response,
)
async def export_audit_trail(
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(_export)],
    format: Annotated[str, Query(pattern="^(csv|pdf)$")] = "csv",
    q: Annotated[str | None, Query(max_length=160)] = None,
    action_type: Annotated[str | None, Query(max_length=60)] = None,
    user_id: uuid.UUID | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> Response:
    rows, total = await export_audit_logs(
        session,
        _filters(
            q=q,
            action_type=action_type,
            user_id=user_id,
            date_from=date_from,
            date_to=date_to,
        ),
        limit=EXPORT_LIMIT,
    )
    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M")
    if format == "pdf":
        now = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
        pdf = render_table_pdf(
            title="OCMS System Activity Audit Trail",
            subtitle=(
                f"Generated {now} · {len(rows)} of {total} matching events"
                + (" · export capped at 5000 rows" if total > len(rows) else "")
            ),
            headers=AUDIT_CSV_HEADERS,
            rows=audit_table_rows(rows),
            column_widths=(0.13, 0.16, 0.12, 0.11, 0.19, 0.29),
        )
        return Response(
            content=pdf,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="audit-trail-{stamp}.pdf"'
            },
        )

    return Response(
        content=audit_csv(rows),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="audit-trail-{stamp}.csv"'
        },
    )


__all__ = ["router"]
