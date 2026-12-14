"""Legacy certificate ingestion and the administrator review workflow.

The OCR pass is only ever a proposal. This service records the scan, seeds a
draft from the parsed fields, and waits for an administrator to confirm or
reject it. Confirmation is the single point where the officer's course history
can change, and it is audited and cache-invalidated like any other history
mutation.
"""

from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import Select, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import invalidate_officer_eligibility
from app.core.config import get_settings
from app.models.courses import Course
from app.models.eligibility import OfficerCourseRecord
from app.models.legacy import LegacyDocumentImport
from app.models.personnel import Officer
from app.models.user import User
from app.schemas.legacy import LegacyDocumentConfirm, LegacyDocumentReject
from app.services.audit import log_activity
from app.services.ocr import OcrResult, extract_text, parse_certificate
from app.services.officers import OfficerNotFound

MAX_PAGE_SIZE = 100


class LegacyDocumentError(Exception):
    """Base class for legacy certificate domain errors."""


class LegacyDocumentNotFound(LegacyDocumentError):
    pass


class LegacyDocumentConflict(LegacyDocumentError):
    pass


class LegacyDocumentValidationError(LegacyDocumentError):
    pass


@dataclass(frozen=True, slots=True)
class LegacyDocumentFilters:
    officer_id: uuid.UUID | None = None
    status: str | None = None
    q: str | None = None


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _checksum(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


async def _load_officer(session: AsyncSession, officer_id: uuid.UUID) -> Officer:
    officer = await session.scalar(
        select(Officer).where(
            Officer.id == officer_id, Officer.deleted_at.is_(None)
        )
    )
    if officer is None:
        raise OfficerNotFound("Officer record not found.")
    return officer


async def ingest_legacy_document(
    session: AsyncSession,
    officer_id: uuid.UUID,
    *,
    filename: str,
    content_type: str,
    content: bytes,
    actor: User,
) -> LegacyDocumentImport:
    settings = get_settings()
    if len(content) > settings.ocr_max_upload_bytes:
        raise LegacyDocumentValidationError(
            f"Certificate scans are limited to {settings.ocr_max_upload_mb} MB."
        )
    if not content:
        raise LegacyDocumentValidationError("The uploaded certificate is empty.")

    officer = await _load_officer(session, officer_id)
    checksum = _checksum(content)
    duplicate = await session.scalar(
        select(LegacyDocumentImport).where(
            LegacyDocumentImport.officer_id == officer.id,
            LegacyDocumentImport.checksum == checksum,
            LegacyDocumentImport.status != "rejected",
            LegacyDocumentImport.deleted_at.is_(None),
        )
    )
    if duplicate is not None:
        raise LegacyDocumentConflict(
            "This certificate has already been uploaded for this officer."
        )

    result: OcrResult = extract_text(content, content_type=content_type)
    if len(result.text.strip()) < settings.ocr_min_characters:
        raise LegacyDocumentValidationError(
            "The scan did not contain enough readable text. Upload a clearer "
            "image or enter the course record manually."
        )

    courses = (
        await session.scalars(
            select(Course).where(Course.deleted_at.is_(None)).order_by(Course.title)
        )
    ).all()
    parsed = parse_certificate(result.text, list(courses))

    document = LegacyDocumentImport(
        officer=officer,
        uploaded_by_id=actor.id,
        status="pending_review",
        original_filename=filename[:255],
        content_type=content_type[:80],
        size_bytes=len(content),
        checksum=checksum,
        document_bytes=content,
        ocr_engine=result.engine,
        ocr_confidence=result.confidence,
        raw_text=result.text,
        draft_warnings=list(parsed.warnings),
        parsed_course_title=parsed.course_title,
        parsed_course_code=parsed.course_code,
        parsed_completion_date=parsed.completion_date,
        parsed_grade=parsed.grade,
        matched_course_id=parsed.matched_course_id,
        match_confidence=parsed.match_confidence,
    )
    session.add(document)
    log_activity(
        session,
        actor=actor,
        action_type="officer.legacy_document_uploaded",
        target_entity=f"Officer · {officer.service_number} · {officer.full_name}",
        description=(
            f"{actor.full_name} uploaded the legacy certificate '{filename}' for "
            f"{officer.full_name} ({officer.service_number}); a draft course "
            "record is awaiting verification."
        ),
    )
    await session.commit()
    return await get_legacy_document(session, document.id)


def _filtered_statement(filters: LegacyDocumentFilters) -> Select[tuple[LegacyDocumentImport]]:
    statement = select(LegacyDocumentImport).where(
        LegacyDocumentImport.deleted_at.is_(None)
    )
    if filters.officer_id is not None:
        statement = statement.where(
            LegacyDocumentImport.officer_id == filters.officer_id
        )
    if filters.status:
        statement = statement.where(LegacyDocumentImport.status == filters.status)
    if filters.q:
        statement = statement.join(
            Officer, Officer.id == LegacyDocumentImport.officer_id
        )
        for term in filters.q.split():
            pattern = f"%{_escape_like(term)}%"
            statement = statement.where(
                or_(
                    LegacyDocumentImport.original_filename.ilike(pattern, escape="\\"),
                    Officer.service_number.ilike(pattern, escape="\\"),
                    Officer.first_name.ilike(pattern, escape="\\"),
                    Officer.last_name.ilike(pattern, escape="\\"),
                )
            )
    return statement.order_by(LegacyDocumentImport.created_at.desc())


async def list_legacy_documents(
    session: AsyncSession,
    filters: LegacyDocumentFilters,
    *,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[LegacyDocumentImport], int, int]:
    page_size = min(max(page_size, 1), MAX_PAGE_SIZE)
    statement = _filtered_statement(filters)
    total = await session.scalar(
        select(func.count()).select_from(statement.order_by(None).subquery())
    )
    total = total or 0
    rows = (
        await session.scalars(
            statement.offset((page - 1) * page_size).limit(page_size)
        )
    ).all()
    pages = (total + page_size - 1) // page_size if total else 0
    return list(rows), total, pages


async def get_legacy_document(
    session: AsyncSession, document_id: uuid.UUID
) -> LegacyDocumentImport:
    document = await session.scalar(
        select(LegacyDocumentImport).where(
            LegacyDocumentImport.id == document_id,
            LegacyDocumentImport.deleted_at.is_(None),
        )
    )
    if document is None:
        raise LegacyDocumentNotFound("Legacy certificate import not found.")
    return document


async def read_document_bytes(
    session: AsyncSession, document: LegacyDocumentImport
) -> bytes:
    content = await session.scalar(
        select(LegacyDocumentImport.document_bytes).where(
            LegacyDocumentImport.id == document.id
        )
    )
    if content is None:
        raise LegacyDocumentNotFound("The stored certificate scan is unavailable.")
    return bytes(content)


async def _resolve_course(
    session: AsyncSession, document: LegacyDocumentImport, course_id: uuid.UUID | None
) -> Course:
    selected_id = course_id or document.matched_course_id
    if selected_id is None:
        raise LegacyDocumentValidationError(
            "Choose the catalogue course this certificate should be recorded against."
        )
    course = await session.scalar(
        select(Course).where(Course.id == selected_id, Course.deleted_at.is_(None))
    )
    if course is None:
        raise LegacyDocumentValidationError("The selected course does not exist.")
    return course


def _reviewed_at() -> datetime:
    return datetime.now(UTC)


async def confirm_legacy_document(
    session: AsyncSession,
    document: LegacyDocumentImport,
    payload: LegacyDocumentConfirm,
    *,
    actor: User,
) -> LegacyDocumentImport:
    if document.status != "pending_review":
        raise LegacyDocumentConflict(
            "Only drafts awaiting review can be confirmed."
        )

    course = await _resolve_course(session, document, payload.course_id)
    completion_date = payload.completion_date or document.parsed_completion_date
    if completion_date is None:
        raise LegacyDocumentValidationError(
            "Enter the completion date printed on the certificate."
        )

    existing = await session.scalar(
        select(OfficerCourseRecord).where(
            OfficerCourseRecord.officer_id == document.officer_id,
            OfficerCourseRecord.course_id == course.id,
            OfficerCourseRecord.status == "completed",
            OfficerCourseRecord.deleted_at.is_(None),
        )
    )
    if existing is not None:
        raise LegacyDocumentConflict(
            f"{course.code} is already recorded as completed for this officer."
        )

    remarks = (
        payload.remarks
        or f"Imported from legacy certificate '{document.original_filename}'."
    )
    record = OfficerCourseRecord(
        officer_id=document.officer_id,
        course_id=course.id,
        source="legacy_certificate",
        status="completed",
        completion_date=completion_date,
        grade=payload.grade or document.parsed_grade,
        remarks=remarks,
    )
    session.add(record)

    document.status = "confirmed"
    document.matched_course = course
    document.parsed_completion_date = completion_date
    if payload.grade:
        document.parsed_grade = payload.grade
    document.confirmed_record = record
    document.reviewed_by_id = actor.id
    document.reviewed_at = _reviewed_at()
    document.review_notes = payload.review_notes
    document.draft_warnings = []

    officer = document.officer
    log_activity(
        session,
        actor=actor,
        action_type="officer.legacy_document_confirmed",
        target_entity=f"Officer · {officer.service_number} · {officer.full_name}",
        description=(
            f"{actor.full_name} verified the legacy certificate "
            f"'{document.original_filename}' and recorded {course.code} "
            f"(completed {completion_date.isoformat()}) for {officer.full_name}."
        ),
    )
    await session.commit()
    await invalidate_officer_eligibility()
    return await get_legacy_document(session, document.id)


async def reject_legacy_document(
    session: AsyncSession,
    document: LegacyDocumentImport,
    payload: LegacyDocumentReject,
    *,
    actor: User,
) -> LegacyDocumentImport:
    if document.status != "pending_review":
        raise LegacyDocumentConflict("Only drafts awaiting review can be rejected.")

    document.status = "rejected"
    document.reviewed_by_id = actor.id
    document.reviewed_at = _reviewed_at()
    document.review_notes = payload.review_notes
    document.draft_warnings = []

    officer = document.officer
    log_activity(
        session,
        actor=actor,
        action_type="officer.legacy_document_rejected",
        target_entity=f"Officer · {officer.service_number} · {officer.full_name}",
        description=(
            f"{actor.full_name} rejected the legacy certificate "
            f"'{document.original_filename}' for {officer.full_name}. "
            f"Reason: {payload.review_notes}"
        ),
    )
    await session.commit()
    return await get_legacy_document(session, document.id)


__all__ = [
    "LegacyDocumentConflict",
    "LegacyDocumentError",
    "LegacyDocumentFilters",
    "LegacyDocumentNotFound",
    "LegacyDocumentValidationError",
    "confirm_legacy_document",
    "get_legacy_document",
    "ingest_legacy_document",
    "list_legacy_documents",
    "read_document_bytes",
    "reject_legacy_document",
]
