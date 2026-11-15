"""Reporting and analytics endpoints with CSV and PDF exports."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permissions
from app.core.permissions import PermissionCode
from app.db.session import get_db
from app.models.user import User
from app.schemas.reports import CompletionReport, CorpsReport, RankReport
from app.services.pdf import render_table_pdf, rows_to_csv
from app.services.reports import completion_report, corps_report, rank_report

router = APIRouter(prefix="/reports", tags=["Reports"])

_read = require_permissions(PermissionCode.REPORTS_READ)
_export = require_permissions(PermissionCode.REPORTS_EXPORT)

RANK_HEADERS = ("Rank", "Abbreviation", "Precedence", "Active officers")
CORPS_HEADERS = ("Corps", "Code", "Active officers")
COMPLETION_HEADERS = (
    "Course",
    "Title",
    "Status",
    "Start",
    "End",
    "Roster",
    "Completed",
    "Incomplete",
    "Completion %",
)


def _download(content: bytes | str, media_type: str, filename: str) -> Response:
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _stamp() -> str:
    return datetime.now(UTC).strftime("%Y%m%d-%H%M")


def _generated_label() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")


@router.get(
    "/officers-by-rank",
    response_model=RankReport,
    summary="Count active officers by rank",
)
async def read_officers_by_rank(
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(_read)],
) -> RankReport:
    return await rank_report(session)


@router.get(
    "/officers-by-corps",
    response_model=CorpsReport,
    summary="Count active officers by corps",
)
async def read_officers_by_corps(
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(_read)],
) -> CorpsReport:
    return await corps_report(session)


@router.get(
    "/course-completion",
    response_model=CompletionReport,
    summary="Course roster sizes and completion rates",
)
async def read_course_completion(
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(_read)],
    status: Annotated[str | None, Query(max_length=30)] = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
) -> CompletionReport:
    return await completion_report(session, status=status, limit=limit)


@router.get(
    "/officers-by-rank/export",
    summary="Export the officers-by-rank report",
    response_class=Response,
)
async def export_officers_by_rank(
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(_export)],
    format: Annotated[str, Query(pattern="^(csv|pdf)$")] = "csv",
) -> Response:
    report = await rank_report(session)
    rows = [
        (row.rank, row.abbreviation, row.precedence, row.officer_count)
        for row in report.items
    ]
    if format == "pdf":
        pdf = render_table_pdf(
            title="Active Officers by Rank",
            subtitle=f"Generated {_generated_label()} · {report.total_officers} active officers",
            headers=RANK_HEADERS,
            rows=rows,
            column_widths=(0.45, 0.15, 0.15, 0.25),
        )
        return _download(pdf, "application/pdf", f"officers-by-rank-{_stamp()}.pdf")
    return _download(
        rows_to_csv(RANK_HEADERS, rows),
        "text/csv; charset=utf-8",
        f"officers-by-rank-{_stamp()}.csv",
    )


@router.get(
    "/officers-by-corps/export",
    summary="Export the officers-by-corps report",
    response_class=Response,
)
async def export_officers_by_corps(
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(_export)],
    format: Annotated[str, Query(pattern="^(csv|pdf)$")] = "csv",
) -> Response:
    report = await corps_report(session)
    rows = [(row.corps, row.code, row.officer_count) for row in report.items]
    if format == "pdf":
        pdf = render_table_pdf(
            title="Active Officers by Corps",
            subtitle=f"Generated {_generated_label()} · {report.total_officers} active officers",
            headers=CORPS_HEADERS,
            rows=rows,
            column_widths=(0.55, 0.15, 0.3),
        )
        return _download(pdf, "application/pdf", f"officers-by-corps-{_stamp()}.pdf")
    return _download(
        rows_to_csv(CORPS_HEADERS, rows),
        "text/csv; charset=utf-8",
        f"officers-by-corps-{_stamp()}.csv",
    )


@router.get(
    "/course-completion/export",
    summary="Export the course completion report",
    response_class=Response,
)
async def export_course_completion(
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(_export)],
    format: Annotated[str, Query(pattern="^(csv|pdf)$")] = "csv",
    status: Annotated[str | None, Query(max_length=30)] = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
) -> Response:
    report = await completion_report(session, status=status, limit=limit)
    rows = [
        (
            row.code,
            row.title,
            row.status,
            row.start_date.isoformat() if row.start_date else "",
            row.end_date.isoformat() if row.end_date else "",
            row.roster_count,
            row.completed_count,
            row.incomplete_count,
            f"{row.completion_rate:.1f}",
        )
        for row in report.items
    ]
    if format == "pdf":
        pdf = render_table_pdf(
            title="Course Completion Rates",
            subtitle=(
                f"Generated {_generated_label()} · "
                f"{report.summary.completion_rate:.1f}% overall completion"
            ),
            headers=COMPLETION_HEADERS,
            rows=rows,
            column_widths=(0.13, 0.3, 0.11, 0.1, 0.1, 0.07, 0.08, 0.06, 0.05),
        )
        return _download(
            pdf, "application/pdf", f"course-completion-{_stamp()}.pdf"
        )
    return _download(
        rows_to_csv(COMPLETION_HEADERS, rows),
        "text/csv; charset=utf-8",
        f"course-completion-{_stamp()}.csv",
    )


__all__ = ["router"]
