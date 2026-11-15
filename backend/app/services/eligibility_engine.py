"""Pure rules engine that compares officer records with course eligibility rules.

The engine deliberately avoids database access so every rule can be exercised in
isolation. Callers supply the course, the officer, the officer's course history,
and an optional approved exception. Precedence is:

1. an approved exception converts any non-eligible outcome to ``exception_approved``;
2. any hard failure makes the officer ``not_eligible``;
3. otherwise any outstanding check makes the outcome ``pending_verification``;
4. otherwise the officer is ``eligible``.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from app.core.clock import local_today
from app.models.courses import Course, CoursePrerequisite
from app.models.eligibility import CourseEligibilityException, OfficerCourseRecord
from app.models.personnel import Officer

PASS = "pass"
FAIL = "fail"
PENDING = "pending"
INFO = "info"

ELIGIBLE = "eligible"
NOT_ELIGIBLE = "not_eligible"
PENDING_VERIFICATION = "pending_verification"
EXCEPTION_APPROVED = "exception_approved"


@dataclass(frozen=True, slots=True)
class EligibilityCheck:
    code: str
    label: str
    status: str
    detail: str

    def as_dict(self) -> dict[str, str]:
        return {
            "code": self.code,
            "label": self.label,
            "status": self.status,
            "detail": self.detail,
        }


@dataclass(frozen=True, slots=True)
class EligibilityDecision:
    category: str
    reason: str
    checks: tuple[EligibilityCheck, ...]
    exception_reason: str | None = None

    @property
    def checks_payload(self) -> list[dict[str, str]]:
        return [check.as_dict() for check in self.checks]


def months_between(start: date, end: date) -> int:
    """Whole calendar months elapsed between two dates."""
    if end <= start:
        return 0
    months = (end.year - start.year) * 12 + (end.month - start.month)
    if end.day < start.day:
        months -= 1
    return max(months, 0)


def years_between(start: date, end: date) -> int:
    return months_between(start, end) // 12


def current_rank_anchor(officer: Officer) -> date | None:
    """The date the officer entered the current rank.

    The promotion date is authoritative. An officer with no promotion date has
    held the current rank since commissioning. When both dates are missing the
    record is incomplete and the outcome is pending verification.
    """
    if officer.date_of_last_promotion is not None:
        return officer.date_of_last_promotion
    return officer.date_commissioned


def _label(rank_code: str | None, title: str | None) -> str:
    return title or rank_code or "Unknown"


def _rank_check(course: Course, officer: Officer) -> EligibilityCheck:
    rule = course.eligibility
    eligible = rule.ranks if rule is not None else []
    eligible_ids = {entry.id for entry in eligible}
    rank = officer.rank
    if rank is not None and rank.id in eligible_ids:
        return EligibilityCheck(
            code="rank",
            label="Current rank",
            status=PASS,
            detail=f"{_label(rank.code, rank.title)} is an eligible rank.",
        )
    allowed = ", ".join(
        sorted(entry.abbreviation or entry.title for entry in eligible)
    )
    current = _label(rank.code, rank.title) if rank is not None else "Not recorded"
    return EligibilityCheck(
        code="rank",
        label="Current rank",
        status=FAIL,
        detail=(
            f"{current} is not among the eligible ranks"
            + (f" ({allowed})." if allowed else ".")
        ),
    )


def _corps_check(course: Course, officer: Officer) -> EligibilityCheck:
    rule = course.eligibility
    eligible = rule.corps if rule is not None else []
    eligible_ids = {entry.id for entry in eligible}
    corps = officer.corps
    if corps is not None and corps.id in eligible_ids:
        return EligibilityCheck(
            code="corps",
            label="Corps",
            status=PASS,
            detail=f"{corps.name} is an eligible corps.",
        )
    allowed = ", ".join(sorted(entry.code for entry in eligible))
    current = corps.name if corps is not None else "Not recorded"
    return EligibilityCheck(
        code="corps",
        label="Corps",
        status=FAIL,
        detail=(
            f"{current} is not among the eligible corps"
            + (f" ({allowed})." if allowed else ".")
        ),
    )


def _officer_type_check(course: Course, officer: Officer) -> EligibilityCheck:
    rule = course.eligibility
    eligible = rule.officer_types if rule is not None else []
    if not eligible:
        return EligibilityCheck(
            code="officer_type",
            label="Officer type",
            status=INFO,
            detail="No officer-type restriction is configured.",
        )
    allowed_ids = {entry.id for entry in eligible}
    allowed = ", ".join(sorted(entry.code for entry in eligible))
    officer_type = officer.officer_type
    if officer_type is None:
        return EligibilityCheck(
            code="officer_type",
            label="Officer type",
            status=PENDING,
            detail=(
                "Officer type is not recorded; the course is restricted to "
                f"{allowed}."
            ),
        )
    if officer_type.id in allowed_ids:
        return EligibilityCheck(
            code="officer_type",
            label="Officer type",
            status=PASS,
            detail=f"{officer_type.name} is an eligible officer type.",
        )
    return EligibilityCheck(
        code="officer_type",
        label="Officer type",
        status=FAIL,
        detail=(
            f"{officer_type.name} is not among the eligible officer types "
            f"({allowed})."
        ),
    )


def _time_in_rank_check(
    course: Course, officer: Officer, today: date
) -> EligibilityCheck:
    rule = course.eligibility
    minimum = rule.min_time_in_rank_months if rule is not None else 0
    if minimum <= 0:
        return EligibilityCheck(
            code="time_in_rank",
            label="Time in current rank",
            status=INFO,
            detail="No minimum time in rank is required.",
        )
    anchor = current_rank_anchor(officer)
    if anchor is None:
        return EligibilityCheck(
            code="time_in_rank",
            label="Time in current rank",
            status=PENDING,
            detail=(
                "The date of last promotion or current-rank history is not "
                "recorded, so time in rank cannot be calculated."
            ),
        )
    months = months_between(anchor, today)
    if months < minimum:
        return EligibilityCheck(
            code="time_in_rank",
            label="Time in current rank",
            status=FAIL,
            detail=(
                f"{months} months in the current rank; {minimum} months are "
                "required."
            ),
        )
    return EligibilityCheck(
        code="time_in_rank",
        label="Time in current rank",
        status=PASS,
        detail=f"{months} months in the current rank (minimum {minimum}).",
    )


def _service_years_check(
    course: Course, officer: Officer, today: date
) -> EligibilityCheck:
    rule = course.eligibility
    minimum = rule.min_years_of_service if rule is not None else 0
    if minimum <= 0:
        return EligibilityCheck(
            code="years_of_service",
            label="Years of service",
            status=INFO,
            detail="No minimum years of service is required.",
        )
    if officer.date_commissioned is None:
        return EligibilityCheck(
            code="years_of_service",
            label="Years of service",
            status=PENDING,
            detail="The commissioning date is not recorded, so service years cannot be calculated.",
        )
    years = years_between(officer.date_commissioned, today)
    if years < minimum:
        return EligibilityCheck(
            code="years_of_service",
            label="Years of service",
            status=FAIL,
            detail=f"{years} years of service; {minimum} years are required.",
        )
    return EligibilityCheck(
        code="years_of_service",
        label="Years of service",
        status=PASS,
        detail=f"{years} years of service (minimum {minimum}).",
    )


def _prerequisite_check(
    prerequisite: CoursePrerequisite,
    records: Sequence[OfficerCourseRecord],
    *,
    has_any_history: bool,
) -> EligibilityCheck:
    if prerequisite.prerequisite_course is not None:
        code = prerequisite.prerequisite_course.code
        label = f"Prerequisite {code}"
        related = [
            record
            for record in records
            if record.course_id == prerequisite.prerequisite_course_id
        ]
        if any(record.status == "completed" for record in related):
            return EligibilityCheck(
                code=f"prerequisite:{code}",
                label=label,
                status=PASS,
                detail=f"Completion of {code} is recorded.",
            )
        if any(record.status == "in_progress" for record in related):
            return EligibilityCheck(
                code=f"prerequisite:{code}",
                label=label,
                status=PENDING,
                detail=f"Prerequisite {code} is in progress and has not been completed.",
            )
        if not has_any_history:
            return EligibilityCheck(
                code=f"prerequisite:{code}",
                label=label,
                status=PENDING,
                detail=(
                    f"No course history is recorded for this officer, so completion "
                    f"of {code} cannot be verified."
                ),
            )
        return EligibilityCheck(
            code=f"prerequisite:{code}",
            label=label,
            status=FAIL,
            detail=f"Completion of prerequisite {code} is not recorded.",
        )

    requirement = prerequisite.requirement
    return EligibilityCheck(
        code="prerequisite:requirement",
        label="Entry requirement",
        status=INFO,
        detail=f"Advisory requirement to verify at nomination review: {requirement}.",
    )


def _course_history_check(
    course: Course, records: Sequence[OfficerCourseRecord]
) -> EligibilityCheck:
    target = [record for record in records if record.course_id == course.id]
    if any(record.status == "completed" for record in target):
        return EligibilityCheck(
            code="course_history",
            label="Course history",
            status=FAIL,
            detail="The officer has already completed this course.",
        )
    if any(record.status == "in_progress" for record in target):
        return EligibilityCheck(
            code="course_history",
            label="Course history",
            status=FAIL,
            detail="The officer is currently on this course.",
        )
    return EligibilityCheck(
        code="course_history",
        label="Course history",
        status=PASS,
        detail="No prior attendance is recorded for this course.",
    )


def _additional_requirements_check(course: Course) -> EligibilityCheck:
    rule = course.eligibility
    text = rule.additional_requirements.strip() if rule is not None else ""
    if not text:
        return EligibilityCheck(
            code="additional_requirements",
            label="Additional requirements",
            status=PASS,
            detail="No additional requirements are configured.",
        )
    return EligibilityCheck(
        code="additional_requirements",
        label="Additional requirements",
        status=INFO,
        detail=f"Advisory requirement to verify at nomination review: {text}",
    )


ADVISORY_CHECK_CODES = frozenset(
    {"additional_requirements", "prerequisite:requirement"}
)


def _eligible_reason(checks: Sequence[EligibilityCheck]) -> str:
    evidence = " ".join(check.detail for check in checks if check.status == PASS)
    advisory = " ".join(
        check.detail
        for check in checks
        if check.status == INFO and check.code in ADVISORY_CHECK_CODES
    )
    reason = f"All eligibility criteria are satisfied. {evidence}".strip()
    return f"{reason} {advisory}".strip()


def evaluate_officer(
    course: Course,
    officer: Officer,
    records: Sequence[OfficerCourseRecord],
    exception: CourseEligibilityException | None = None,
    *,
    today: date | None = None,
    approver_name: str | None = None,
) -> EligibilityDecision:
    """Evaluate one officer against a course's eligibility configuration."""
    if course.eligibility is None:
        return EligibilityDecision(
            category=PENDING_VERIFICATION,
            reason=(
                "Pending verification: the course eligibility rule is incomplete."
            ),
            checks=(
                EligibilityCheck(
                    code="rule",
                    label="Eligibility rule",
                    status=PENDING,
                    detail="The course eligibility rule is not configured.",
                ),
            ),
        )

    assessment_date = today or local_today()
    checks: list[EligibilityCheck] = []

    if officer.is_active:
        checks.append(
            EligibilityCheck(
                code="active",
                label="Service status",
                status=PASS,
                detail="The officer record is active.",
            )
        )
    else:
        checks.append(
            EligibilityCheck(
                code="active",
                label="Service status",
                status=FAIL,
                detail="The officer record is inactive and cannot be nominated.",
            )
        )

    checks.append(_rank_check(course, officer))
    checks.append(_corps_check(course, officer))
    checks.append(_officer_type_check(course, officer))
    checks.append(_time_in_rank_check(course, officer, assessment_date))
    checks.append(_service_years_check(course, officer, assessment_date))

    mandatory = [
        prerequisite
        for prerequisite in course.prerequisites
        if prerequisite.is_mandatory
    ]
    optional = [
        prerequisite
        for prerequisite in course.prerequisites
        if not prerequisite.is_mandatory
    ]
    has_any_history = len(records) > 0
    for prerequisite in mandatory:
        checks.append(
            _prerequisite_check(
                prerequisite, records, has_any_history=has_any_history
            )
        )
    for prerequisite in optional:
        if prerequisite.prerequisite_course is not None:
            code = prerequisite.prerequisite_course.code
            detail = f"Optional prerequisite {code}; completion is not enforced."
        else:
            code = "requirement"
            detail = f"Optional entry requirement: {prerequisite.requirement}."
        checks.append(
            EligibilityCheck(
                code=f"optional:{code}",
                label="Optional prerequisite",
                status=INFO,
                detail=detail,
            )
        )

    checks.append(_course_history_check(course, records))
    checks.append(_additional_requirements_check(course))

    failures = [check for check in checks if check.status == FAIL]
    outstanding = [check for check in checks if check.status == PENDING]

    if failures:
        category = NOT_ELIGIBLE
        reason = "Not eligible: " + " ".join(
            check.detail for check in failures
        )
        if outstanding:
            reason += " Pending verification: " + " ".join(
                check.detail for check in outstanding
            )
    elif outstanding:
        category = PENDING_VERIFICATION
        reason = "Pending verification: " + " ".join(
            check.detail for check in outstanding
        )
    else:
        category = ELIGIBLE
        reason = _eligible_reason(checks)

    exception_reason: str | None = None
    if exception is not None and category != ELIGIBLE:
        exception_reason = exception.reason.strip()
        if exception_reason:
            approver = approver_name or "an authorised approver"
            category = EXCEPTION_APPROVED
            reason = (
                f"Exception approved by {approver}: {exception_reason} "
                f"Engine assessment: {reason}"
            )

    return EligibilityDecision(
        category=category,
        reason=reason,
        checks=tuple(checks),
        exception_reason=exception_reason,
    )
