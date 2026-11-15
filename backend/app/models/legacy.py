"""Scanned legacy certificates awaiting verification as course records."""

from __future__ import annotations

from datetime import date, datetime
from uuid import UUID

from sqlalchemy import (
    JSON,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.courses import Course
from app.models.eligibility import OfficerCourseRecord
from app.models.personnel import Officer
from app.models.user import User

LEGACY_DOCUMENT_STATUSES = ("pending_review", "confirmed", "rejected")


class LegacyDocumentImport(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """One OCR pass over a scanned certificate.

    The extracted fields are a **proposal** only. Nothing reaches the officer's
    course history until an administrator corrects and confirms the draft, so a
    poor scan can never silently corrupt a service record.
    """

    __tablename__ = "legacy_document_imports"
    __table_args__ = (
        Index("ix_legacy_imports_officer_status", "officer_id", "status"),
        Index("ix_legacy_imports_status_created", "status", "created_at"),
    )

    officer_id: Mapped[UUID] = mapped_column(
        ForeignKey("officers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    uploaded_by_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="pending_review",
        server_default="pending_review",
        index=True,
    )

    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(80), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    # Holding the source scan lets a later reviewer verify the draft without a
    # separate document vault. Deferred so list queries never load the bytes.
    document_bytes: Mapped[bytes] = mapped_column(
        LargeBinary, nullable=False, deferred=True
    )

    ocr_engine: Mapped[str] = mapped_column(String(40), nullable=False, default="tesseract")
    ocr_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    raw_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    # Parsing caveats captured at upload time, so the reviewer still sees them
    # after a reload instead of having to re-parse against a changed catalogue.
    draft_warnings: Mapped[list[str]] = mapped_column(
        JSON, nullable=False, default=list, server_default="[]"
    )

    parsed_course_title: Mapped[str | None] = mapped_column(String(200), nullable=True)
    parsed_course_code: Mapped[str | None] = mapped_column(String(40), nullable=True)
    parsed_completion_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    parsed_grade: Mapped[str | None] = mapped_column(String(40), nullable=True)
    matched_course_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("courses.id", ondelete="SET NULL"), nullable=True, index=True
    )
    match_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)

    reviewed_by_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    review_notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    confirmed_record_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("officer_course_records.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    officer: Mapped[Officer] = relationship(lazy="selectin")
    matched_course: Mapped[Course | None] = relationship(lazy="selectin")
    uploaded_by: Mapped[User | None] = relationship(
        foreign_keys=[uploaded_by_id], lazy="selectin"
    )
    reviewed_by: Mapped[User | None] = relationship(
        foreign_keys=[reviewed_by_id], lazy="selectin"
    )
    confirmed_record: Mapped[OfficerCourseRecord | None] = relationship(lazy="selectin")

    def __repr__(self) -> str:
        return f"<LegacyDocumentImport {self.original_filename} {self.status}>"


__all__ = ["LEGACY_DOCUMENT_STATUSES", "LegacyDocumentImport"]
