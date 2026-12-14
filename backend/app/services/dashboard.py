"""Live command dashboard metrics and workflow summaries."""

from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import distinct, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.clock import local_today
from app.core.permissions import PermissionCode
from app.models.assessment import CourseAttendance
from app.models.courses import Course
from app.models.eligibility import CourseEligibilityEvaluation
from app.models.personnel import Officer
from app.models.user import User
from app.models.workflow import CourseNomination
from app.schemas.dashboard import (
    DashboardCourseItem,
    DashboardNominationItem,
    DashboardSummary,
    UpcomingCourseAlert,
)

# Courses that have been released for planning but have not started delivery.
UPCOMING_COURSE_STATUSES = (
    "published",
    "upcoming",
    "open_for_nomination",
    "nomination_closed",
    "awaiting_attendance",
)
ELIGIBLE_CATEGORIES = ("eligible", "exception_approved")
UPCOMING_ALERT_LIMIT = 5
UPCOMING_WINDOW_DAYS = 30
PIPELINE_STATUSES = (*UPCOMING_COURSE_STATUSES, "on_course")
PENDING_NOMINATION_STATUSES = (
    "submitted",
    "under_review",
    "recommended",
)
QUEUE_LIMIT = 5


async def dashboard_summary(
    session: AsyncSession,
    *,
    actor: User,
    today: date | None = None,
) -> DashboardSummary:
    as_of = today or local_today()
    window_end = as_of + timedelta(days=UPCOMING_WINDOW_DAYS)
    total_officers = (
        await session.scalar(
            select(func.count())
            .select_from(Officer)
            .where(Officer.deleted_at.is_(None))
        )
    ) or 0
    active_courses = (
        await session.scalar(
            select(func.count())
            .select_from(Course)
            .where(Course.deleted_at.is_(None), Course.status == "on_course")
        )
    ) or 0
    pending_nominations = (
        await session.scalar(
            select(func.count())
            .select_from(CourseNomination)
            .where(
                CourseNomination.deleted_at.is_(None),
                CourseNomination.status.in_(PENDING_NOMINATION_STATUSES),
            )
        )
    ) or 0
    attendance_counts = dict(
        (
            await session.execute(
                select(CourseAttendance.attendance_status, func.count())
                .join(Course, Course.id == CourseAttendance.course_id)
                .where(
                    CourseAttendance.deleted_at.is_(None),
                    Course.deleted_at.is_(None),
                    Course.status == "on_course",
                    CourseAttendance.attendance_status.in_(("present", "absent")),
                )
                .group_by(CourseAttendance.attendance_status)
            )
        ).all()
    )
    recorded_attendance = sum(attendance_counts.values())
    attendance_rate = (
        round(attendance_counts.get("present", 0) * 100 / recorded_attendance, 1)
        if recorded_attendance
        else None
    )
    pipeline_courses = list(
        (
            await session.scalars(
                select(Course)
                .where(
                    Course.deleted_at.is_(None),
                    Course.status.in_(PIPELINE_STATUSES),
                )
                .order_by(
                    Course.start_date.is_(None),
                    Course.start_date,
                    Course.code,
                )
                .limit(QUEUE_LIMIT)
            )
        ).all()
    )
    nomination_queue_visible = any(
        actor.has_permission(permission.value)
        for permission in (
            PermissionCode.NOMINATIONS_CREATE,
            PermissionCode.NOMINATIONS_REVIEW,
            PermissionCode.NOMINATIONS_APPROVE,
        )
    )
    pending_nomination_rows = []
    if nomination_queue_visible:
        pending_nomination_rows = list(
            (
                await session.scalars(
                    select(CourseNomination)
                    .where(
                        CourseNomination.deleted_at.is_(None),
                        CourseNomination.status.in_(PENDING_NOMINATION_STATUSES),
                    )
                    .options(
                        selectinload(CourseNomination.course),
                        selectinload(CourseNomination.officer),
                    )
                    .order_by(
                        CourseNomination.updated_at.desc(),
                        CourseNomination.id.desc(),
                    )
                    .limit(QUEUE_LIMIT)
                )
            ).all()
        )
    courses = list(
        (
            await session.scalars(
                select(Course)
                .where(
                    Course.deleted_at.is_(None),
                    Course.status.in_(UPCOMING_COURSE_STATUSES),
                    Course.start_date.is_not(None),
                    Course.start_date >= as_of,
                    Course.start_date <= window_end,
                )
                .order_by(Course.start_date, Course.code)
            )
        ).all()
    )
    course_ids = [course.id for course in courses]
    eligibility_filter = (
        CourseEligibilityEvaluation.course_id.in_(course_ids),
        CourseEligibilityEvaluation.category.in_(ELIGIBLE_CATEGORIES),
        Officer.is_active.is_(True),
    )
    per_course = {}
    distinct_officers = 0
    if course_ids:
        per_course = {
            course_id: count
            for course_id, count in (
                await session.execute(
                    select(
                        CourseEligibilityEvaluation.course_id,
                        func.count(
                            distinct(CourseEligibilityEvaluation.officer_id)
                        ),
                    )
                    .join(
                        Officer,
                        Officer.id == CourseEligibilityEvaluation.officer_id,
                    )
                    .where(*eligibility_filter)
                    .group_by(CourseEligibilityEvaluation.course_id)
                )
            ).all()
        }
        distinct_officers = (
            await session.scalar(
                select(func.count(distinct(CourseEligibilityEvaluation.officer_id)))
                .join(Officer, Officer.id == CourseEligibilityEvaluation.officer_id)
                .where(*eligibility_filter)
            )
        ) or 0

    alerts = [
        UpcomingCourseAlert(
            course_id=course.id,
            code=course.code,
            title=course.title,
            start_date=course.start_date,
            status=course.status,
            eligible_officers=per_course.get(course.id, 0),
        )
        for course in courses[:UPCOMING_ALERT_LIMIT]
        if course.start_date is not None
    ]

    return DashboardSummary(
        as_of=as_of,
        window_end=window_end,
        window_days=UPCOMING_WINDOW_DAYS,
        total_officers=total_officers,
        active_courses=active_courses,
        pending_nominations=pending_nominations,
        attendance_rate=attendance_rate,
        nomination_queue_visible=nomination_queue_visible,
        upcoming_courses=len(courses),
        eligible_officers=distinct_officers,
        eligible_assignments=sum(per_course.values()),
        upcoming=alerts,
        course_pipeline=[
            DashboardCourseItem(
                id=course.id,
                code=course.code,
                title=course.title,
                status=course.status,
                start_date=course.start_date,
            )
            for course in pipeline_courses
        ],
        nomination_queue=[
            DashboardNominationItem(
                id=nomination.id,
                course_code=nomination.course.code,
                course_title=nomination.course.title,
                officer_name=nomination.officer.full_name,
                service_number=nomination.officer.service_number,
                status=nomination.status,
                updated_at=nomination.updated_at,
            )
            for nomination in pending_nomination_rows
        ],
    )
