"""Persisted organization and feedback defaults."""

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Integer, JSON, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.feedback_defaults import (
    DEFAULT_FEEDBACK_INSTRUCTIONS,
    DEFAULT_FEEDBACK_QUESTIONS,
)
from app.db.base import Base


class SystemSettings(Base):
    __tablename__ = "system_settings"
    __table_args__ = (
        CheckConstraint("id = 1", name="singleton"),
        CheckConstraint(
            "feedback_link_expire_hours BETWEEN 1 AND 720",
            name="feedback_expiry_range",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    organization_name: Mapped[str] = mapped_column(
        String(200), nullable=False, default="Nigerian Army OCMS"
    )
    contact_email: Mapped[str | None] = mapped_column(String(254), nullable=True)
    contact_phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    feedback_link_expire_hours: Mapped[int] = mapped_column(
        Integer, nullable=False, default=168
    )
    feedback_default_instructions: Mapped[str] = mapped_column(
        Text, nullable=False, default=DEFAULT_FEEDBACK_INSTRUCTIONS
    )
    feedback_default_questions: Mapped[list[dict[str, object]]] = mapped_column(
        JSON,
        nullable=False,
        default=lambda: [dict(question) for question in DEFAULT_FEEDBACK_QUESTIONS],
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
