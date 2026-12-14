"""Command dashboard counters for upcoming courses and eligible officers."""

from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import distinct, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import local_today
from app.models.courses import Course
from app.models.eligibility import CourseEligibilityEvaluation
from app.models.personnel import Officer
from app.schemas.dashboard import DashboardSummary, UpcomingCourseAlert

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


async def dashboard_summary(
    session: AsyncSession, *, today: date | None = None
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
    courses = list(
        (
            await session.scalars(
                select(Course)
                .where(
                    Course.status.in_(UPCOMING_COURSE_STATUSES),
                    Course.start_date.is_not(None),
                    Course.start_date >= as_of,
                    Course.start_date <= window_end,
                )
                .order_by(Course.start_date, Course.code)
            )
        ).all()
    )
    if not courses:
        return DashboardSummary(
            as_of=as_of,
            window_end=window_end,
            window_days=UPCOMING_WINDOW_DAYS,
            total_officers=total_officers,
            upcoming_courses=0,
            eligible_officers=0,
            eligible_assignments=0,
            upcoming=[],
        )

    course_ids = [course.id for course in courses]
    eligibility_filter = (
        CourseEligibilityEvaluation.course_id.in_(course_ids),
        CourseEligibilityEvaluation.category.in_(ELIGIBLE_CATEGORIES),
        Officer.is_active.is_(True),
    )
    per_course = {
        course_id: count
        for course_id, count in (
            await session.execute(
                select(
                    CourseEligibilityEvaluation.course_id,
                    func.count(distinct(CourseEligibilityEvaluation.officer_id)),
                )
                .join(Officer, Officer.id == CourseEligibilityEvaluation.officer_id)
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
        upcoming_courses=len(courses),
        eligible_officers=distinct_officers,
        eligible_assignments=sum(per_course.values()),
        upcoming=alerts,
    )
