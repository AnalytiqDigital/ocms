"""Backfill officer course history for assignments completed before PT-9.01.

Verified grades now write ``officer_course_records``; this script fills the gap
for assignments that were completed before that fix. It is idempotent and
skips any officer/course pair that already has a record.

Run from the backend directory against the target database:

    python -m scripts.backfill_course_records --dry-run
    python -m scripts.backfill_course_records
"""

import argparse
import asyncio
import sys
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import SessionLocal, engine
from app.models.assessment import CourseAttendance, CourseGrade
from app.models.courses import Course
from app.models.eligibility import OfficerCourseRecord
from app.models.workflow import CourseAssignment

COMPLETED_GRADES = frozenset({"distinction", "merit", "pass"})


@dataclass(frozen=True, slots=True)
class BackfillSummary:
    examined: int = 0
    created: int = 0
    skipped: int = 0


def _completion_date(
    attendance: CourseAttendance,
    course: Course,
    assignment: CourseAssignment,
):
    if attendance.completed_at is not None:
        return attendance.completed_at.date()
    if course.end_date is not None:
        return course.end_date
    return assignment.assigned_at.date()


async def backfill(session: AsyncSession, *, apply: bool) -> BackfillSummary:
    examined = created = skipped = 0
    rows = (
        await session.execute(
            select(CourseAssignment, CourseAttendance, CourseGrade, Course)
            .join(
                CourseAttendance,
                CourseAttendance.assignment_id == CourseAssignment.id,
            )
            .join(Course, Course.id == CourseAssignment.course_id)
            .outerjoin(
                CourseGrade, CourseGrade.assignment_id == CourseAssignment.id
            )
            .where(CourseAssignment.status == "completed")
        )
    ).all()

    for assignment, attendance, grade, course in rows:
        examined += 1
        existing = await session.scalar(
            select(OfficerCourseRecord.id).where(
                OfficerCourseRecord.officer_id == assignment.officer_id,
                OfficerCourseRecord.course_id == assignment.course_id,
            )
        )
        if existing is not None:
            skipped += 1
            continue

        created += 1
        if not apply:
            continue

        completed = grade is None or grade.grade in COMPLETED_GRADES
        session.add(
            OfficerCourseRecord(
                officer_id=assignment.officer_id,
                course_id=assignment.course_id,
                source="attendance",
                source_attendance_id=attendance.id,
                status="completed" if completed else "failed",
                completion_date=(
                    _completion_date(attendance, course, assignment)
                    if completed
                    else None
                ),
                grade=grade.grade if grade is not None else None,
                remarks="Backfilled from a completed course assignment.",
            )
        )

    if apply and created:
        await session.commit()

    return BackfillSummary(examined=examined, created=created, skipped=skipped)


async def run_backfill(*, apply: bool) -> BackfillSummary:
    try:
        async with SessionLocal() as session:
            return await backfill(session, apply=apply)
    finally:
        await engine.dispose()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Backfill officer course records from completed assignments."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report how many records would be created without writing.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        summary = asyncio.run(run_backfill(apply=not args.dry_run))
    except SQLAlchemyError as exc:
        print(f"Backfill failed: {exc}", file=sys.stderr)
        print(
            "Check DATABASE_URL and that `alembic upgrade head` has already run.",
            file=sys.stderr,
        )
        return 1

    action = "would create" if args.dry_run else "created"
    print(
        f"Examined {summary.examined} completed assignments; "
        f"{action} {summary.created} course records; "
        f"{summary.skipped} already present."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
