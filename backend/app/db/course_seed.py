"""Idempotent legacy course catalogue for the Nigerian Army training estate.

Each seeded course carries the three mandatory nomination criteria: eligible
ranks, eligible corps, and at least one prerequisite course or entry
requirement. The fourteen records span every supported course status so the
workspace demonstrates the full lifecycle out of the box.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.courses import (
    Course,
    CourseCategory,
    CourseEligibilityRule,
    CourseFinancialRecord,
    CourseMaterial,
    CoursePrerequisite,
)
from app.models.personnel import Corps, OfficerType, Rank

COURSE_CATEGORY_SEED: tuple[dict[str, str], ...] = (
    {
        "code": "BASIC",
        "name": "Basic and Recruit Training",
        "description": (
            "Entry-level military training for recruits and newly commissioned officers."
        ),
    },
    {
        "code": "OFFICER",
        "name": "Officer Development",
        "description": "Progressive leadership and command courses for commissioned officers.",
    },
    {
        "code": "STAFF",
        "name": "Staff and Command",
        "description": "Staff college, command, and strategic studies programmes.",
    },
    {
        "code": "SPECIALIST",
        "name": "Specialist and Technical",
        "description": "Technical, engineering, signals, and specialist warfighting skills.",
    },
    {
        "code": "LOGISTICS",
        "name": "Logistics and Administration",
        "description": "Supply, transport, ordnance, maintenance, and finance courses.",
    },
    {
        "code": "HEALTH",
        "name": "Medical and Health",
        "description": "Medical operations, field health, and clinical support training.",
    },
    {
        "code": "PHYSICAL",
        "name": "Physical Training and Sports",
        "description": "Physical training instruction, fitness testing, and sports administration.",
    },
    {
        "code": "CYBER",
        "name": "Cyber and Information",
        "description": "Cyber operations, information warfare, and communications security.",
    },
)

COURSE_SEED: tuple[dict[str, object], ...] = (
    {
        "code": "RC-BCT-01",
        "legacy_number": 1,
        "title": "Recruit Basic Combat Training",
        "category": "BASIC",
        "organising_body": "Training and Doctrine Command (TRADOC)",
        "description": (
            "The foundation course for all enlisted personnel, covering drill, "
            "marksmanship, fieldcraft, military law, and basic tactics."
        ),
        "status": "completed",
        "nomination_open": date(2025, 1, 6),
        "nomination_close": date(2025, 1, 24),
        "start": date(2025, 2, 3),
        "end": date(2025, 5, 30),
        "slots": 600,
        "rank_codes": ("PTE", "LCPL"),
        "corps_codes": ("INF", "ARM", "ART", "ENG", "SIG"),
        "officer_type_codes": ("REC",),
        "min_time_in_rank_months": 0,
        "min_years_of_service": 0,
        "additional_requirements": "Medical fitness category A and minimum age of 18.",
        "prerequisites": (
            {"requirement": "Valid Nigerian Army enlistment letter."},
        ),
        "materials": (
            {
                "title": "Recruit Training Syllabus",
                "material_type": "syllabus",
                "reference": "TRADOC/BCT/SYL/2025",
                "is_required": True,
                "display_order": 1,
            },
            {
                "title": "Nigerian Army Code of Conduct",
                "material_type": "reading",
                "reference": "NA/COC/01",
                "is_required": True,
                "display_order": 2,
            },
        ),
        "financial": {
            "fee_amount": Decimal("0"),
            "allowance_amount": Decimal("45000"),
            "funding_source": "Nigerian Army Training Vote",
            "budget_code": "TRADOC/BCT/2025",
        },
        "published_on": date(2024, 12, 10),
    },
    {
        "code": "YO-BOC-02",
        "legacy_number": 2,
        "title": "Young Officers' Basic Course",
        "category": "OFFICER",
        "organising_body": "Training and Doctrine Command (TRADOC)",
        "description": (
            "Initial commissioning course that prepares second lieutenants and "
            "lieutenants for platoon-level command and regimental duties."
        ),
        "status": "completed",
        "nomination_open": date(2025, 4, 1),
        "nomination_close": date(2025, 4, 25),
        "start": date(2025, 5, 5),
        "end": date(2025, 12, 12),
        "slots": 180,
        "rank_codes": ("2LT", "LT"),
        "corps_codes": ("INF", "ARM", "ART", "ENG", "SIG", "INT"),
        "officer_type_codes": ("REG", "DSSC", "SSC"),
        "min_time_in_rank_months": 0,
        "min_years_of_service": 0,
        "additional_requirements": "Commissioning scroll and security clearance.",
        "prerequisites": (
            {
                "requirement": (
                    "Nigerian Defence Academy graduation or completion of Direct "
                    "Short Service cadet training."
                )
            },
        ),
        "materials": (
            {
                "title": "Young Officers' Course Handbook",
                "material_type": "manual",
                "reference": "TRADOC/YOC/HB/2025",
                "is_required": True,
                "display_order": 1,
            },
        ),
        "financial": {
            "fee_amount": Decimal("0"),
            "allowance_amount": Decimal("60000"),
            "funding_source": "Nigerian Army Training Vote",
            "budget_code": "TRADOC/YOC/2025",
        },
        "published_on": date(2025, 2, 14),
    },
    {
        "code": "PL-CC-03",
        "legacy_number": 3,
        "title": "Platoon Commanders' Course",
        "category": "OFFICER",
        "organising_body": "Infantry Corps Centre",
        "description": (
            "Tactical and leadership course for officers assuming platoon command "
            "in manoeuvre and combat support units."
        ),
        "status": "completed",
        "nomination_open": date(2025, 6, 2),
        "nomination_close": date(2025, 6, 20),
        "start": date(2025, 7, 7),
        "end": date(2025, 10, 31),
        "slots": 120,
        "rank_codes": ("LT", "CAPT"),
        "corps_codes": ("INF", "ARM", "ART", "ENG"),
        "officer_type_codes": ("REG", "DSSC", "SSC", "CONV"),
        "min_time_in_rank_months": 12,
        "min_years_of_service": 3,
        "additional_requirements": "Successful completion of the Young Officers' Basic Course.",
        "prerequisites": (
            {"course": "YO-BOC-02", "requirement": "Young Officers' Basic Course"},
        ),
        "materials": (
            {
                "title": "Platoon Commanders' Tactical Manual",
                "material_type": "manual",
                "reference": "ICC/PLCDR/TAC/2025",
                "is_required": True,
                "display_order": 1,
            },
        ),
        "financial": {
            "fee_amount": Decimal("0"),
            "allowance_amount": Decimal("75000"),
            "funding_source": "Nigerian Army Training Vote",
            "budget_code": "ICC/PLC/2025",
        },
        "published_on": date(2025, 4, 28),
    },
    {
        "code": "CO-CC-04",
        "legacy_number": 4,
        "title": "Company Commanders' Course",
        "category": "STAFF",
        "organising_body": "Infantry Corps Centre",
        "description": (
            "Advanced command course preparing captains and majors for company "
            "command, administration, and combined arms integration."
        ),
        "status": "on_course",
        "nomination_open": date(2025, 8, 4),
        "nomination_close": date(2025, 8, 22),
        "start": date(2025, 9, 1),
        "end": date(2026, 12, 18),
        "slots": 90,
        "rank_codes": ("CAPT", "MAJ"),
        "corps_codes": ("INF", "ARM", "ART", "ENG", "SIG"),
        "officer_type_codes": ("REG", "DSSC", "CONV"),
        "min_time_in_rank_months": 18,
        "min_years_of_service": 6,
        "additional_requirements": "Recommendation of the commanding officer.",
        "prerequisites": (
            {"course": "PL-CC-03", "requirement": "Platoon Commanders' Course"},
        ),
        "materials": (
            {
                "title": "Company Command Study Guide",
                "material_type": "reading",
                "reference": "ICC/COMD/SG/2025",
                "is_required": True,
                "display_order": 1,
            },
            {
                "title": "Company Command Assessment Form",
                "material_type": "form",
                "reference": "ICC/COMD/AF/2025",
                "is_required": True,
                "display_order": 2,
            },
        ),
        "financial": {
            "fee_amount": Decimal("0"),
            "allowance_amount": Decimal("85000"),
            "funding_source": "Nigerian Army Training Vote",
            "budget_code": "ICC/COC/2025",
        },
        "published_on": date(2025, 7, 1),
    },
    {
        "code": "BC-BN-05",
        "legacy_number": 5,
        "title": "Battalion Commanders' Course",
        "category": "STAFF",
        "organising_body": "Army War College Nigeria",
        "description": (
            "Command preparation for lieutenant colonels and majors selected for "
            "battalion command, covering operations, logistics, and command climate."
        ),
        "status": "deferred",
        "nomination_open": date(2026, 1, 12),
        "nomination_close": date(2026, 1, 30),
        "start": date(2026, 2, 16),
        "end": date(2026, 8, 28),
        "slots": 60,
        "rank_codes": ("MAJ", "LTCOL"),
        "corps_codes": ("INF", "ARM", "ART", "ENG", "SIG"),
        "officer_type_codes": ("REG",),
        "min_time_in_rank_months": 24,
        "min_years_of_service": 10,
        "additional_requirements": "Command board nomination and medical fitness category A.",
        "prerequisites": (
            {"course": "CO-CC-04", "requirement": "Company Commanders' Course"},
        ),
        "materials": (
            {
                "title": "Battalion Command Directive",
                "material_type": "reading",
                "reference": "AWCN/BNCDR/DIR/2026",
                "is_required": True,
                "display_order": 1,
            },
        ),
        "financial": {
            "fee_amount": Decimal("0"),
            "allowance_amount": Decimal("95000"),
            "funding_source": "Nigerian Army Training Vote",
            "budget_code": "AWCN/BNC/2026",
        },
        "published_on": date(2025, 12, 5),
    },
    {
        "code": "JSC-06",
        "legacy_number": 6,
        "title": "Junior Staff Course",
        "category": "STAFF",
        "organising_body": "Armed Forces Command and Staff College, Jaji",
        "description": (
            "Joint staff training for captains and majors covering operational "
            "planning, staff duties, and inter-service coordination."
        ),
        "status": "awaiting_attendance",
        "nomination_open": date(2026, 3, 2),
        "nomination_close": date(2026, 3, 20),
        "start": date(2026, 9, 7),
        "end": date(2027, 6, 25),
        "slots": 80,
        "rank_codes": ("CAPT", "MAJ"),
        "corps_codes": ("INF", "ARM", "ART", "ENG", "SIG", "INT", "ORD", "EME", "ST"),
        "officer_type_codes": ("REG", "DSSC", "CONV"),
        "min_time_in_rank_months": 12,
        "min_years_of_service": 6,
        "additional_requirements": "Command or staff appointment recommendation.",
        "prerequisites": (
            {"course": "CO-CC-04", "requirement": "Company Commanders' Course"},
        ),
        "materials": (
            {
                "title": "Junior Staff Course Joining Instructions",
                "material_type": "form",
                "reference": "AFCSC/JSC/JI/2026",
                "is_required": True,
                "display_order": 1,
            },
        ),
        "financial": {
            "fee_amount": Decimal("25000"),
            "allowance_amount": Decimal("110000"),
            "funding_source": "Defence Headquarters Training Budget",
            "budget_code": "AFCSC/JSC/2026",
        },
        "published_on": date(2026, 1, 20),
    },
    {
        "code": "SSC-07",
        "legacy_number": 7,
        "title": "Senior Staff Course",
        "category": "STAFF",
        "organising_body": "Armed Forces Command and Staff College, Jaji",
        "description": (
            "Senior leadership and joint operational planning course for officers "
            "marked for senior staff and command appointments."
        ),
        "status": "upcoming",
        "nomination_open": date(2026, 11, 2),
        "nomination_close": date(2026, 11, 20),
        "start": date(2027, 1, 11),
        "end": date(2027, 12, 10),
        "slots": 45,
        "rank_codes": ("MAJ", "LTCOL"),
        "corps_codes": ("INF", "ARM", "ART", "ENG", "SIG", "INT", "MED", "ORD", "EME", "ST"),
        "officer_type_codes": ("REG",),
        "min_time_in_rank_months": 18,
        "min_years_of_service": 12,
        "additional_requirements": (
            "Completion of the Junior Staff Course with distinction or credit."
        ),
        "prerequisites": (
            {"course": "JSC-06", "requirement": "Junior Staff Course"},
        ),
        "materials": (
            {
                "title": "Senior Staff Course Prospectus",
                "material_type": "syllabus",
                "reference": "AFCSC/SSC/PRO/2027",
                "is_required": True,
                "display_order": 1,
            },
        ),
        "financial": {
            "fee_amount": Decimal("35000"),
            "allowance_amount": Decimal("125000"),
            "funding_source": "Defence Headquarters Training Budget",
            "budget_code": "AFCSC/SSC/2027",
        },
        "published_on": date(2026, 9, 14),
    },
    {
        "code": "NDC-08",
        "legacy_number": 8,
        "title": "National Defence Course",
        "category": "STAFF",
        "organising_body": "National Defence College, Abuja",
        "description": (
            "Strategic-level course for colonels and brigadier generals covering "
            "national security, defence policy, and strategic leadership."
        ),
        "status": "published",
        "nomination_open": date(2027, 1, 4),
        "nomination_close": date(2027, 1, 22),
        "start": date(2027, 2, 8),
        "end": date(2027, 12, 3),
        "slots": 30,
        "rank_codes": ("COL", "BRIGGEN"),
        "corps_codes": (
            "INF",
            "ARM",
            "ART",
            "ENG",
            "SIG",
            "INT",
            "AVN",
            "MED",
            "ORD",
            "EME",
            "ST",
            "LEG",
            "FIN",
        ),
        "officer_type_codes": ("REG",),
        "min_time_in_rank_months": 24,
        "min_years_of_service": 18,
        "additional_requirements": "Chief of Army Staff nomination and security vetting.",
        "prerequisites": (
            {"course": "SSC-07", "requirement": "Senior Staff Course"},
        ),
        "materials": (
            {
                "title": "National Defence Course Brochure",
                "material_type": "reading",
                "reference": "NDC/NDC/BRO/2027",
                "is_required": False,
                "display_order": 1,
            },
        ),
        "financial": {
            "fee_amount": Decimal("50000"),
            "allowance_amount": Decimal("150000"),
            "funding_source": "National Defence College Budget",
            "budget_code": "NDC/NDC/2027",
        },
        "published_on": date(2026, 10, 30),
    },
    {
        "code": "SIG-ACC-09",
        "legacy_number": 9,
        "title": "Advanced Communications and Cyber Course",
        "category": "SPECIALIST",
        "organising_body": "Nigerian Army Signals Corps",
        "description": (
            "Advanced signals course covering secure communications, electronic "
            "warfare, and cyber defence for communications officers."
        ),
        "status": "open_for_nomination",
        "nomination_open": date(2026, 11, 2),
        "nomination_close": date(2026, 12, 4),
        "start": date(2027, 1, 18),
        "end": date(2027, 5, 14),
        "slots": 40,
        "rank_codes": ("CAPT", "MAJ"),
        "corps_codes": ("SIG", "INT"),
        "officer_type_codes": ("REG", "DSSC", "SSC"),
        "min_time_in_rank_months": 12,
        "min_years_of_service": 5,
        "additional_requirements": "Top secret security clearance.",
        "prerequisites": (
            {
                "requirement": (
                    "Basic Signals Officer Course or an equivalent communications "
                    "qualification."
                )
            },
        ),
        "materials": (
            {
                "title": "Cyber Operations Reading List",
                "material_type": "reading",
                "reference": "SIG/CYBER/RL/2027",
                "is_required": True,
                "display_order": 1,
            },
            {
                "title": "Secure Communications Lab Guide",
                "material_type": "manual",
                "reference": "SIG/ACC/LAB/2027",
                "is_required": True,
                "display_order": 2,
            },
        ),
        "financial": {
            "fee_amount": Decimal("20000"),
            "allowance_amount": Decimal("90000"),
            "funding_source": "Nigerian Army Signals Corps Vote",
            "budget_code": "SIG/ACC/2027",
        },
        "published_on": date(2026, 10, 1),
    },
    {
        "code": "LOG-SMC-10",
        "legacy_number": 10,
        "title": "Logistics and Supply Management Course",
        "category": "LOGISTICS",
        "organising_body": "Nigerian Army College of Logistics",
        "description": (
            "Logistics course for supply, transport, ordnance, and maintenance "
            "officers covering sustainment planning and inventory control."
        ),
        "status": "nomination_closed",
        "nomination_open": date(2026, 9, 1),
        "nomination_close": date(2026, 10, 16),
        "start": date(2026, 11, 23),
        "end": date(2027, 3, 12),
        "slots": 55,
        "rank_codes": ("CAPT", "MAJ"),
        "corps_codes": ("ORD", "EME", "ST", "FIN"),
        "officer_type_codes": ("REG", "DSSC", "CONV"),
        "min_time_in_rank_months": 12,
        "min_years_of_service": 5,
        "additional_requirements": "Logistics or supply appointment experience.",
        "prerequisites": (
            {
                "requirement": (
                    "Unit logistics officer appointment or a recognised supply "
                    "chain qualification."
                )
            },
        ),
        "materials": (
            {
                "title": "Army Logistics Doctrine Extract",
                "material_type": "reading",
                "reference": "NACOL/LOG/DOC/2026",
                "is_required": True,
                "display_order": 1,
            },
        ),
        "financial": {
            "fee_amount": Decimal("15000"),
            "allowance_amount": Decimal("80000"),
            "funding_source": "Nigerian Army Logistics Vote",
            "budget_code": "NACOL/SMC/2026",
        },
        "published_on": date(2026, 7, 20),
    },
    {
        "code": "MED-OPS-11",
        "legacy_number": 11,
        "title": "Medical Operations Course",
        "category": "HEALTH",
        "organising_body": "Nigerian Army Medical Corps",
        "description": (
            "Field medical operations course for medical officers covering casualty "
            "evacuation, trauma care, and deployed health support."
        ),
        "status": "cancelled",
        "nomination_open": date(2026, 6, 1),
        "nomination_close": date(2026, 6, 19),
        "start": date(2026, 7, 6),
        "end": date(2026, 9, 25),
        "slots": 35,
        "rank_codes": ("CAPT", "MAJ", "LTCOL"),
        "corps_codes": ("MED",),
        "officer_type_codes": ("REG", "DSSC", "SSC"),
        "min_time_in_rank_months": 12,
        "min_years_of_service": 4,
        "additional_requirements": "Current medical licence and field deployment clearance.",
        "prerequisites": (
            {
                "requirement": (
                    "Registered medical practitioner with documented field medical "
                    "experience."
                )
            },
        ),
        "materials": (
            {
                "title": "Field Medical Operations Manual",
                "material_type": "manual",
                "reference": "MED/OPS/MAN/2026",
                "is_required": True,
                "display_order": 1,
            },
        ),
        "financial": {
            "fee_amount": Decimal("0"),
            "allowance_amount": Decimal("95000"),
            "funding_source": "Nigerian Army Medical Corps Vote",
            "budget_code": "MED/OPS/2026",
        },
        "published_on": date(2026, 4, 8),
    },
    {
        "code": "PT-INST-12",
        "legacy_number": 12,
        "title": "Physical Training Instructors' Course",
        "category": "PHYSICAL",
        "organising_body": "Nigerian Army Physical Training Corps",
        "description": (
            "Instructor course covering physical training doctrine, fitness testing, "
            "injury prevention, and sports administration."
        ),
        "status": "draft",
        "nomination_open": date(2027, 2, 1),
        "nomination_close": date(2027, 2, 19),
        "start": date(2027, 3, 1),
        "end": date(2027, 6, 11),
        "slots": 50,
        "rank_codes": ("LCPL", "CPL", "SGT", "2LT", "LT"),
        "corps_codes": ("PT", "INF"),
        "officer_type_codes": ("REC", "REG", "DSSC", "CONV"),
        "min_time_in_rank_months": 6,
        "min_years_of_service": 1,
        "additional_requirements": "Pass the instructor physical fitness assessment.",
        "prerequisites": (
            {"course": "RC-BCT-01", "requirement": "Recruit Basic Combat Training"},
        ),
        "materials": (
            {
                "title": "Physical Training Instructor Syllabus",
                "material_type": "syllabus",
                "reference": "PT/INST/SYL/2027",
                "is_required": True,
                "display_order": 1,
            },
        ),
        "financial": {
            "fee_amount": Decimal("0"),
            "allowance_amount": Decimal("55000"),
            "funding_source": "Nigerian Army Physical Training Vote",
            "budget_code": "PT/INST/2027",
        },
    },
    {
        "code": "CBRN-13",
        "legacy_number": 13,
        "title": "CBRN Defence Course",
        "category": "SPECIALIST",
        "organising_body": "Nigerian Army School of Military Engineering",
        "description": (
            "Chemical, biological, radiological, and nuclear defence course for "
            "specialist response teams and unit defence instructors."
        ),
        "status": "draft",
        "nomination_open": None,
        "nomination_close": None,
        "start": None,
        "end": None,
        "slots": None,
        "rank_codes": ("CPL", "SGT", "SSGT", "2LT", "LT", "CAPT"),
        "corps_codes": ("ENG", "MED", "SIG", "INF"),
        "officer_type_codes": ("REG", "DSSC", "CONV"),
        "min_time_in_rank_months": 6,
        "min_years_of_service": 2,
        "additional_requirements": "Unit CBRN defence nomination.",
        "prerequisites": (
            {
                "requirement": (
                    "Basic CBRN awareness training or an engineer defence "
                    "qualification."
                )
            },
        ),
        "materials": (
            {
                "title": "CBRN Defence Reference Cards",
                "material_type": "reading",
                "reference": "NASME/CBRN/REF/2027",
                "is_required": False,
                "display_order": 1,
            },
        ),
        "financial": None,
    },
    {
        "code": "CYB-OPS-14",
        "legacy_number": 14,
        "title": "Cyber Operations Officers' Course",
        "category": "CYBER",
        "organising_body": "Nigerian Army Cyber Command",
        "description": (
            "Cyber operations course covering network defence, threat intelligence, "
            "and offensive cyber planning in support of Army operations."
        ),
        "status": "archived",
        "nomination_open": date(2024, 2, 5),
        "nomination_close": date(2024, 2, 23),
        "start": date(2024, 3, 4),
        "end": date(2024, 6, 28),
        "slots": 25,
        "rank_codes": ("LT", "CAPT"),
        "corps_codes": ("SIG", "INT"),
        "officer_type_codes": ("REG", "DSSC"),
        "min_time_in_rank_months": 12,
        "min_years_of_service": 4,
        "additional_requirements": "Network administration certification.",
        "prerequisites": (
            {
                "requirement": (
                    "Network administration certification or signals intelligence "
                    "experience."
                )
            },
        ),
        "materials": (
            {
                "title": "Cyber Operations Course Archive",
                "material_type": "link",
                "reference": "https://cyber.army.mil.ng/training/archive",
                "is_required": False,
                "display_order": 1,
            },
        ),
        "financial": {
            "fee_amount": Decimal("0"),
            "allowance_amount": Decimal("85000"),
            "funding_source": "Nigerian Army Cyber Command Vote",
            "budget_code": "CYBER/OPS/2024",
        },
        "published_on": date(2024, 1, 8),
        "archived_on": date(2024, 12, 16),
    },
)


@dataclass(frozen=True, slots=True)
class CourseSeedSummary:
    categories: int
    courses: int
    created: int


def _as_datetime(value: object) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day, tzinfo=UTC)
    raise TypeError(f"Unsupported course seed date value: {value!r}")


async def seed_course_catalogue(session: AsyncSession) -> CourseSeedSummary:
    """Create the legacy course catalogue once, leaving curated edits intact."""
    categories = {
        category.code: category
        for category in (await session.scalars(select(CourseCategory))).all()
    }
    for entry in COURSE_CATEGORY_SEED:
        category = categories.get(entry["code"])
        if category is None:
            category = CourseCategory(code=entry["code"])
            categories[entry["code"]] = category
            session.add(category)
        category.name = entry["name"]
        category.description = entry["description"]
        category.is_active = True

    ranks = {rank.code: rank for rank in (await session.scalars(select(Rank))).all()}
    corps = {entry.code: entry for entry in (await session.scalars(select(Corps))).all()}
    officer_types = {
        entry.code: entry for entry in (await session.scalars(select(OfficerType))).all()
    }

    existing = {
        course.code: course for course in (await session.scalars(select(Course))).all()
    }
    created = 0
    compiled: dict[str, Course] = dict(existing)

    for entry in COURSE_SEED:
        code = str(entry["code"])
        if code in compiled:
            continue

        course = Course(
            code=code,
            legacy_number=int(entry["legacy_number"]),  # type: ignore[arg-type]
            title=str(entry["title"]),
            category=categories[str(entry["category"])],
            organising_body=str(entry["organising_body"]),
            description=str(entry["description"]),
            status=str(entry["status"]),
            nomination_open_date=entry["nomination_open"],  # type: ignore[arg-type]
            nomination_close_date=entry["nomination_close"],  # type: ignore[arg-type]
            start_date=entry["start"],  # type: ignore[arg-type]
            end_date=entry["end"],  # type: ignore[arg-type]
            slots=entry["slots"],  # type: ignore[arg-type]
            published_at=_as_datetime(entry.get("published_on")),
            archived_at=_as_datetime(entry.get("archived_on")),
        )

        rule = CourseEligibilityRule(
            min_time_in_rank_months=int(entry["min_time_in_rank_months"]),  # type: ignore[arg-type]
            min_years_of_service=int(entry["min_years_of_service"]),  # type: ignore[arg-type]
            additional_requirements=str(entry["additional_requirements"]),
        )
        rule.ranks = [ranks[code] for code in entry["rank_codes"]]  # type: ignore[union-attr]
        rule.corps = [corps[code] for code in entry["corps_codes"]]  # type: ignore[union-attr]
        rule.officer_types = [
            officer_types[code] for code in entry["officer_type_codes"]  # type: ignore[union-attr]
        ]
        course.eligibility = rule

        for prerequisite in entry["prerequisites"]:  # type: ignore[union-attr]
            prerequisite_code = prerequisite.get("course")
            if prerequisite_code is not None:
                if prerequisite_code not in compiled:
                    raise ValueError(
                        f"Course {code} references unknown prerequisite {prerequisite_code}."
                    )
                course.prerequisites.append(
                    CoursePrerequisite(
                        prerequisite_course=compiled[prerequisite_code],
                        requirement=str(prerequisite.get("requirement", "")),
                    )
                )
            else:
                course.prerequisites.append(
                    CoursePrerequisite(
                        requirement=str(prerequisite["requirement"]),
                    )
                )

        for material in entry["materials"]:  # type: ignore[union-attr]
            course.materials.append(CourseMaterial(**material))

        financial = entry.get("financial")
        if financial is not None:
            course.financial_record = CourseFinancialRecord(**financial)

        session.add(course)
        compiled[code] = course
        created += 1

    await session.commit()
    return CourseSeedSummary(
        categories=len(COURSE_CATEGORY_SEED),
        courses=len(COURSE_SEED),
        created=created,
    )
