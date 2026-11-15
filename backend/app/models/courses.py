"""Course catalogue, eligibility criteria, materials, and financial records."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Table,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.personnel import Corps, OfficerType, Rank

COURSE_STATUSES = (
    "draft",
    "published",
    "upcoming",
    "open_for_nomination",
    "nomination_closed",
    "awaiting_attendance",
    "on_course",
    "completed",
    "deferred",
    "cancelled",
    "archived",
)

COURSE_MATERIAL_TYPES = ("syllabus", "manual", "reading", "form", "link")

_STATUS_SQL = ", ".join(f"'{value}'" for value in COURSE_STATUSES)
_MATERIAL_TYPE_SQL = ", ".join(f"'{value}'" for value in COURSE_MATERIAL_TYPES)

course_eligible_ranks = Table(
    "course_eligible_ranks",
    Base.metadata,
    Column(
        "eligibility_rule_id",
        ForeignKey("course_eligibility_rules.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "rank_id",
        ForeignKey("ranks.id", ondelete="RESTRICT"),
        primary_key=True,
    ),
)

course_eligible_corps = Table(
    "course_eligible_corps",
    Base.metadata,
    Column(
        "eligibility_rule_id",
        ForeignKey("course_eligibility_rules.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "corps_id",
        ForeignKey("corps.id", ondelete="RESTRICT"),
        primary_key=True,
    ),
)

course_eligible_officer_types = Table(
    "course_eligible_officer_types",
    Base.metadata,
    Column(
        "eligibility_rule_id",
        ForeignKey("course_eligibility_rules.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "officer_type_id",
        ForeignKey("officer_types.id", ondelete="RESTRICT"),
        primary_key=True,
    ),
)


class CourseCategory(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "course_categories"

    code: Mapped[str] = mapped_column(String(30), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )

    courses: Mapped[list[Course]] = relationship(back_populates="category")

    def __repr__(self) -> str:
        return f"<CourseCategory {self.code}>"


class Course(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A course serial in the Army training catalogue.

    Course status is lifecycle-controlled by the service layer. Dates and the
    three mandatory eligibility criteria are validated before publication.
    """

    __tablename__ = "courses"
    __table_args__ = (
        CheckConstraint(f"status IN ({_STATUS_SQL})", name="status_valid"),
        CheckConstraint(
            "nomination_open_date IS NULL OR nomination_close_date IS NULL "
            "OR nomination_close_date >= nomination_open_date",
            name="nomination_dates_valid",
        ),
        CheckConstraint(
            "start_date IS NULL OR end_date IS NULL OR end_date >= start_date",
            name="course_dates_valid",
        ),
        CheckConstraint(
            "nomination_close_date IS NULL OR start_date IS NULL "
            "OR nomination_close_date <= start_date",
            name="nominations_close_before_start",
        ),
        CheckConstraint("slots IS NULL OR slots > 0", name="slots_positive"),
        CheckConstraint(
            "legacy_number IS NULL OR legacy_number > 0", name="legacy_number_positive"
        ),
        Index("ix_courses_status_start", "status", "start_date"),
        Index("ix_courses_category_status", "category_id", "status"),
    )

    code: Mapped[str] = mapped_column(String(40), nullable=False, unique=True, index=True)
    legacy_number: Mapped[int | None] = mapped_column(
        Integer, nullable=True, unique=True, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    category_id: Mapped[UUID] = mapped_column(
        ForeignKey("course_categories.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    organising_body: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")

    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="draft", server_default="draft", index=True
    )

    nomination_open_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    nomination_close_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    slots: Mapped[int | None] = mapped_column(Integer, nullable=True)

    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    archived_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    category: Mapped[CourseCategory] = relationship(
        back_populates="courses", lazy="selectin"
    )
    eligibility: Mapped[CourseEligibilityRule | None] = relationship(
        back_populates="course",
        cascade="all, delete-orphan",
        passive_deletes=True,
        uselist=False,
        lazy="selectin",
    )
    prerequisites: Mapped[list[CoursePrerequisite]] = relationship(
        back_populates="course",
        cascade="all, delete-orphan",
        passive_deletes=True,
        foreign_keys="CoursePrerequisite.course_id",
        order_by="CoursePrerequisite.created_at",
        lazy="selectin",
    )
    materials: Mapped[list[CourseMaterial]] = relationship(
        back_populates="course",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="CourseMaterial.display_order",
        lazy="selectin",
    )
    financial_record: Mapped[CourseFinancialRecord | None] = relationship(
        back_populates="course",
        cascade="all, delete-orphan",
        passive_deletes=True,
        uselist=False,
        lazy="selectin",
    )

    def __repr__(self) -> str:
        return f"<Course {self.code}>"


class CourseEligibilityRule(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Eligibility thresholds plus the mandatory rank, corps, and officer-type sets."""

    __tablename__ = "course_eligibility_rules"
    __table_args__ = (
        CheckConstraint(
            "min_time_in_rank_months >= 0", name="min_time_in_rank_non_negative"
        ),
        CheckConstraint(
            "min_years_of_service >= 0", name="min_years_service_non_negative"
        ),
    )

    course_id: Mapped[UUID] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    min_time_in_rank_months: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    min_years_of_service: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    additional_requirements: Mapped[str] = mapped_column(
        Text, nullable=False, default=""
    )

    course: Mapped[Course] = relationship(back_populates="eligibility")
    ranks: Mapped[list[Rank]] = relationship(
        secondary=course_eligible_ranks, lazy="selectin", order_by="Rank.precedence"
    )
    corps: Mapped[list[Corps]] = relationship(
        secondary=course_eligible_corps, lazy="selectin", order_by="Corps.name"
    )
    officer_types: Mapped[list[OfficerType]] = relationship(
        secondary=course_eligible_officer_types,
        lazy="selectin",
        order_by="OfficerType.name",
    )


class CoursePrerequisite(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A required prior course or a documented non-course entry requirement."""

    __tablename__ = "course_prerequisites"
    __table_args__ = (
        UniqueConstraint(
            "course_id", "prerequisite_course_id", name="course_prerequisite_unique"
        ),
        CheckConstraint(
            "prerequisite_course_id IS NOT NULL OR length(trim(requirement)) > 0",
            name="prerequisite_defined",
        ),
        CheckConstraint(
            "prerequisite_course_id IS NULL OR prerequisite_course_id <> course_id",
            name="prerequisite_not_self",
        ),
    )

    course_id: Mapped[UUID] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    prerequisite_course_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("courses.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    requirement: Mapped[str] = mapped_column(String(250), nullable=False, default="")
    is_mandatory: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")

    course: Mapped[Course] = relationship(
        back_populates="prerequisites", foreign_keys=[course_id]
    )
    prerequisite_course: Mapped[Course | None] = relationship(
        foreign_keys=[prerequisite_course_id], lazy="selectin"
    )


class CourseMaterial(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "course_materials"
    __table_args__ = (
        CheckConstraint(
            f"material_type IN ({_MATERIAL_TYPE_SQL})", name="material_type_valid"
        ),
        Index("ix_course_materials_course_order", "course_id", "display_order"),
    )

    course_id: Mapped[UUID] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    material_type: Mapped[str] = mapped_column(
        String(30), nullable=False, default="syllabus", server_default="syllabus"
    )
    reference: Mapped[str | None] = mapped_column(String(300), nullable=True)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    is_required: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    display_order: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )

    course: Mapped[Course] = relationship(back_populates="materials")


class CourseFinancialRecord(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "course_financial_records"
    __table_args__ = (
        CheckConstraint("fee_amount >= 0", name="fee_non_negative"),
        CheckConstraint("allowance_amount >= 0", name="allowance_non_negative"),
    )

    course_id: Mapped[UUID] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    fee_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0"), server_default="0"
    )
    allowance_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0"), server_default="0"
    )
    currency: Mapped[str] = mapped_column(
        String(3), nullable=False, default="NGN", server_default="NGN"
    )
    funding_source: Mapped[str] = mapped_column(String(150), nullable=False)
    budget_code: Mapped[str | None] = mapped_column(String(60), nullable=True)
    remarks: Mapped[str] = mapped_column(Text, nullable=False, default="")

    course: Mapped[Course] = relationship(back_populates="financial_record")


__all__ = [
    "COURSE_MATERIAL_TYPES",
    "COURSE_STATUSES",
    "Course",
    "CourseCategory",
    "CourseEligibilityRule",
    "CourseFinancialRecord",
    "CourseMaterial",
    "CoursePrerequisite",
    "course_eligible_corps",
    "course_eligible_officer_types",
    "course_eligible_ranks",
]
