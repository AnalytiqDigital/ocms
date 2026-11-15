"""Idempotent seed for the mandatory career-progression rulebook.

The default rules pair each commissioned rank with the course its cohort must
complete before the tenure window closes. Every course below already lists the
rule's rank among its eligible ranks, so the gap analysis only nominates
officers the course's own eligibility rules would accept.

The seed is all-or-nothing: if any rules already exist, curated edits are left
untouched.
"""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.courses import Course
from app.models.personnel import Rank
from app.models.progression import CareerProgressionRule

PROGRESSION_RULE_SEED: tuple[dict[str, object], ...] = (
    {
        "rank_code": "2LT",
        "course_code": "YO-BOC-02",
        "max_time_in_rank_months": 18,
        "title": "Young Officers' Basic Course before substantive Lieutenant",
        "rationale": (
            "Officers must complete the Young Officers' Basic Course within 18 "
            "months of commissioning."
        ),
    },
    {
        "rank_code": "LT",
        "course_code": "PL-CC-03",
        "max_time_in_rank_months": 24,
        "title": "Platoon Commanders' Course before substantive Captain",
        "rationale": (
            "Lieutenants must qualify as platoon commanders within 24 months of "
            "promotion."
        ),
    },
    {
        "rank_code": "CAPT",
        "course_code": "JSC-06",
        "max_time_in_rank_months": 36,
        "title": "Junior Staff Course before substantive Major",
        "rationale": (
            "Captains must complete the Junior Staff Course within 36 months to "
            "remain competitive for staff employment."
        ),
    },
    {
        "rank_code": "MAJ",
        "course_code": "SSC-07",
        "max_time_in_rank_months": 36,
        "title": "Senior Staff Course before substantive Lieutenant Colonel",
        "rationale": (
            "Majors must complete the Senior Staff Course within 36 months of "
            "promotion."
        ),
    },
    {
        "rank_code": "LTCOL",
        "course_code": "BC-BN-05",
        "max_time_in_rank_months": 48,
        "title": "Battalion Commanders' Course before command tenure closes",
        "rationale": (
            "Lieutenant Colonels must hold the Battalion Commanders' Course "
            "within 48 months to be eligible for command appointments."
        ),
    },
    {
        "rank_code": "COL",
        "course_code": "NDC-08",
        "max_time_in_rank_months": 60,
        "title": "National Defence Course before substantive Brigadier General",
        "rationale": (
            "Colonels must complete the National Defence Course within 60 months "
            "of promotion."
        ),
    },
)


async def seed_progression_rules(session: AsyncSession) -> int:
    existing = await session.scalar(
        select(func.count()).select_from(CareerProgressionRule)
    )
    if existing:
        return 0

    ranks = {
        rank.code: rank for rank in (await session.scalars(select(Rank))).all()
    }
    courses = {
        course.code: course
        for course in (
            await session.scalars(
                select(Course).where(Course.deleted_at.is_(None))
            )
        ).all()
    }

    created = 0
    for entry in PROGRESSION_RULE_SEED:
        rank = ranks.get(str(entry["rank_code"]))
        course = courses.get(str(entry["course_code"]))
        if rank is None or course is None:
            continue
        session.add(
            CareerProgressionRule(
                rank_id=rank.id,
                course_id=course.id,
                max_time_in_rank_months=int(entry["max_time_in_rank_months"]),
                title=str(entry["title"]),
                rationale=str(entry["rationale"]),
                is_active=True,
            )
        )
        created += 1

    if created:
        await session.flush()
    return created


__all__ = ["PROGRESSION_RULE_SEED", "seed_progression_rules"]
