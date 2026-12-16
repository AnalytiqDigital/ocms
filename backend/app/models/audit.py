"""Immutable system activity log for privileged and administrative actions."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    PrimaryKeyConstraint,
    String,
    Text,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.user import User

# Canonical action identifiers written by the service layer. The column is an
# open string so new activity can be recorded without a schema migration.
AUDIT_ACTION_TYPES = (
    "auth.login",
    "auth.2fa_enabled",
    "auth.2fa_disabled",
    "auth.2fa_reset",
    "officer.created",
    "officer.updated",
    "officer.archived",
    "officer.promoted",
    "officer.legacy_document_uploaded",
    "officer.legacy_document_confirmed",
    "officer.legacy_document_rejected",
    "nomination.created",
    "nomination.submitted",
    "nomination.review_started",
    "nomination.recommended",
    "nomination.approved",
    "nomination.rejected",
    "nomination.returned",
    "nomination.withdrawn",
    "nomination.override_injected",
    "nomination.override_removed",
    "nomination.bulk_created",
    "assignment.cancelled",
    "eligibility.exception_approved",
    "eligibility.gap_rules_updated",
    "user.created",
    "user.updated",
    "user.deactivated",
    "user.deleted",
    "user.restored",
    "user.password_reset",
    "settings.updated",
)


class AuditLog(Base):
    """One immutable record of a system activity.

    ``actor_name`` and ``actor_role`` are denormalised so the trail remains
    readable after an account is renamed, deactivated, or deleted.

    The table is declaratively partitioned by ``timestamp`` on PostgreSQL, so
    the primary key must include the partition column. ``id`` stays unique and
    is still the ORM identity alongside ``timestamp``; nothing references the
    audit row by id alone.
    """

    __tablename__ = "audit_logs"
    __table_args__ = (
        PrimaryKeyConstraint("id", "timestamp", name="pk_audit_logs"),
        Index("ix_audit_logs_timestamp", "timestamp"),
        Index("ix_audit_logs_action_timestamp", "action_type", "timestamp"),
        Index("ix_audit_logs_user_timestamp", "user_id", "timestamp"),
        {"postgresql_partition_by": "RANGE (timestamp)"},
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), nullable=False, default=uuid.uuid4
    )
    user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    actor_name: Mapped[str] = mapped_column(String(150), nullable=False, default="")
    actor_role: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    action_type: Mapped[str] = mapped_column(String(60), nullable=False)
    target_entity: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
        server_default=func.now(),
    )

    user: Mapped[User | None] = relationship("User", lazy="selectin")

    def __repr__(self) -> str:
        return f"<AuditLog {self.action_type} {self.target_entity}>"


__all__ = ["AUDIT_ACTION_TYPES", "AuditLog"]
