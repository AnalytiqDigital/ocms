"""Tesseract OCR pipeline for scanned legacy course certificates.

Two concerns are deliberately separated:

* :func:`extract_text` owns the external dependency. It converts an uploaded
  scan to text and reports why it could not (missing binary, unsupported image,
  timeout) so the API can answer with an actionable status.
* :func:`parse_certificate` is a pure function over text and the course
  catalogue. It never touches Tesseract or the database, which keeps the
  drafting rules testable without the binary installed.

Nothing here writes to the officer record. The parsed values only seed a draft
that an administrator must confirm before the history changes.
"""

from __future__ import annotations

import io
import re
from dataclasses import dataclass
from datetime import date
from difflib import SequenceMatcher
from typing import TYPE_CHECKING
from uuid import UUID

from app.core.clock import local_today
from app.core.config import get_settings

if TYPE_CHECKING:
    from collections.abc import Sequence

    from app.models.courses import Course

OCR_ENGINE = "tesseract"
MATCH_THRESHOLD = 0.6
MIN_SERVICE_YEAR = 1950

IMAGE_CONTENT_TYPES = frozenset(
    {
        "image/png",
        "image/jpeg",
        "image/jpg",
        "image/tiff",
        "image/bmp",
        "image/webp",
        "image/gif",
    }
)
IMAGE_EXTENSIONS = frozenset({".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp", ".gif"})

_MONTHS = {
    "jan": 1,
    "january": 1,
    "feb": 2,
    "february": 2,
    "mar": 3,
    "march": 3,
    "apr": 4,
    "april": 4,
    "may": 5,
    "jun": 6,
    "june": 6,
    "jul": 7,
    "july": 7,
    "aug": 8,
    "august": 8,
    "sep": 9,
    "sept": 9,
    "september": 9,
    "oct": 10,
    "october": 10,
    "nov": 11,
    "november": 11,
    "dec": 12,
    "december": 12,
}

_DATE_HINTS = ("complet", "award", "graduat", "qualif", "pass", "issued", "date")
_GRADE_PATTERN = re.compile(
    r"\bgrade\s*[:\-]?\s*"
    r"(distinction|merit|credit|pass|fail|excellent|satisfactory|very good|good|"
    r"a\+|a|b\+|b|c\+|c|d|e)\b",
    re.IGNORECASE,
)
_CODE_PATTERN = re.compile(r"\b([A-Z]{2,6})[\s/-]?(\d{1,4})\b")


class OcrError(Exception):
    """Base class for graceful OCR failures."""


class OcrUnavailable(OcrError):
    """The OCR engine or its image library is not installed."""


class OcrUnsupportedFile(OcrError):
    """The uploaded file is not a supported raster image."""


class OcrTimeout(OcrError):
    """Tesseract exceeded the configured processing budget."""


@dataclass(frozen=True, slots=True)
class OcrResult:
    text: str
    engine: str
    confidence: float | None


@dataclass(frozen=True, slots=True)
class ParsedCertificate:
    course_title: str | None
    course_code: str | None
    completion_date: date | None
    grade: str | None
    matched_course_id: UUID | None
    matched_course_code: str | None
    matched_course_title: str | None
    match_confidence: float
    warnings: tuple[str, ...]


def extract_text(content: bytes, *, content_type: str) -> OcrResult:
    """Run Tesseract over an uploaded image and return its text and confidence."""
    if content_type.lower() not in IMAGE_CONTENT_TYPES:
        raise OcrUnsupportedFile(
            "Upload a scanned certificate as PNG, JPEG, TIFF, BMP, WEBP, or GIF."
        )

    try:
        import pytesseract
        from PIL import Image, UnidentifiedImageError
    except ImportError as exc:  # pragma: no cover - installation guard
        raise OcrUnavailable(
            "The OCR engine is not installed on this server. Install pytesseract "
            "and Pillow, then restart the API."
        ) from exc

    settings = get_settings()
    if settings.tesseract_cmd:
        pytesseract.pytesseract.tesseract_cmd = settings.tesseract_cmd

    try:
        pytesseract.get_tesseract_version()
    except pytesseract.TesseractNotFoundError as exc:
        raise OcrUnavailable(
            "Tesseract OCR is not installed or not on PATH. Install it and set "
            "TESSERACT_CMD to the executable if it lives outside PATH."
        ) from exc
    except OSError as exc:  # pragma: no cover - platform-specific binary failure
        raise OcrUnavailable(
            "Tesseract OCR could not be started. Check the TESSERACT_CMD path."
        ) from exc

    try:
        with Image.open(io.BytesIO(content)) as image:
            data = pytesseract.image_to_data(
                image,
                lang=settings.ocr_languages,
                output_type=pytesseract.Output.DICT,
                timeout=settings.ocr_timeout_seconds,
            )
    except UnidentifiedImageError as exc:
        raise OcrUnsupportedFile(
            "The uploaded file could not be read as an image."
        ) from exc
    except RuntimeError as exc:
        raise OcrTimeout(
            "OCR took longer than the configured limit. Upload a smaller scan or "
            "raise OCR_TIMEOUT_SECONDS."
        ) from exc

    lines: dict[tuple[int, int, int], list[str]] = {}
    confidences: list[float] = []
    for index, raw_word in enumerate(data.get("text", [])):
        word = (raw_word or "").strip()
        if not word:
            continue
        key = (
            int(data["block_num"][index]),
            int(data["par_num"][index]),
            int(data["line_num"][index]),
        )
        lines.setdefault(key, []).append(word)
        try:
            score = float(data["conf"][index])
        except (TypeError, ValueError):
            score = -1.0
        if score >= 0:
            confidences.append(score)

    text = "\n".join(" ".join(parts) for _, parts in sorted(lines.items()))
    confidence = round(sum(confidences) / len(confidences), 2) if confidences else None
    return OcrResult(text=text, engine=OCR_ENGINE, confidence=confidence)


def _squash(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def _parse_year(value: str) -> int | None:
    year = int(value)
    if len(value) == 2:
        year += 1900 if year >= 70 else 2000
    return year


def _safe_date(year: int, month: int, day: int) -> date | None:
    if not (MIN_SERVICE_YEAR <= year <= local_today().year):
        return None
    try:
        return date(year, month, day)
    except ValueError:
        return None


def _month_number(value: str) -> int | None:
    return _MONTHS.get(value.lower().rstrip("."))


def _date_from_line(line: str) -> tuple[date | None, str | None]:
    iso = re.search(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", line)
    if iso:
        found = _safe_date(int(iso[1]), int(iso[2]), int(iso[3]))
        if found:
            return found, None

    day_month = re.search(
        r"\b(\d{1,2})(?:st|nd|rd|th)?[\s,./-]+([A-Za-z]{3,9})[\s,./-]+(\d{2,4})\b", line
    )
    if day_month:
        month = _month_number(day_month[2])
        year = _parse_year(day_month[3])
        if month and year:
            found = _safe_date(year, month, int(day_month[1]))
            if found:
                return found, None

    month_day = re.search(
        r"\b([A-Za-z]{3,9})[\s,./-]+(\d{1,2})(?:st|nd|rd|th)?[\s,./-]+(\d{2,4})\b", line
    )
    if month_day:
        month = _month_number(month_day[1])
        year = _parse_year(month_day[3])
        if month and year:
            found = _safe_date(year, month, int(month_day[2]))
            if found:
                return found, None

    numeric = re.search(r"\b(\d{1,2})[/.-](\d{1,2})[/.-](\d{2,4})\b", line)
    if numeric:
        first, second = int(numeric[1]), int(numeric[2])
        year = _parse_year(numeric[3])
        warning = None
        if second > 12 and first <= 12:
            # Month-first (MM/DD) is the only reading that makes sense.
            month, day = first, second
            warning = "The certificate uses a month-first numeric date."
        else:
            month, day = second, first
        found = _safe_date(year, month, day)
        if found:
            return found, warning

    month_year = re.search(r"\b([A-Za-z]{3,9})[\s,./-]+(\d{4})\b", line)
    if month_year:
        month = _month_number(month_year[1])
        if month:
            found = _safe_date(int(month_year[2]), month, 1)
            if found:
                return found, (
                    "Only the month and year were legible; the completion date was "
                    "set to the first day of that month."
                )

    year_only = re.search(r"\b(19\d{2}|20\d{2})\b", line)
    if year_only:
        found = _safe_date(int(year_only[1]), 1, 1)
        if found:
            return found, (
                "Only the year was legible; the completion date was set to "
                "1 January of that year."
            )
    return None, None


def _extract_date(text: str) -> tuple[date | None, str | None]:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    for line in lines:
        lowered = line.lower()
        if any(hint in lowered for hint in ("complet", "award", "graduat", "qualif")):
            found, warning = _date_from_line(line)
            if found:
                return found, warning
    for line in lines:
        if any(hint in line.lower() for hint in _DATE_HINTS):
            found, warning = _date_from_line(line)
            if found:
                return found, warning
    for line in lines:
        found, warning = _date_from_line(line)
        if found:
            return found, warning
    return None, None


def _extract_grade(text: str) -> str | None:
    match = _GRADE_PATTERN.search(text)
    return match[1].title() if match else None


def _candidates(lines: list[str]) -> list[str]:
    candidates = [line for line in lines if len(_squash(line)) >= 4]
    for first, second in zip(lines, lines[1:], strict=False):
        joined = f"{first} {second}".strip()
        if len(_squash(joined)) >= 4:
            candidates.append(joined)
    return candidates


def _match_course(
    text: str, courses: Sequence[Course]
) -> tuple[Course | None, str | None, str | None, float]:
    """Return the best catalogue match, the line it matched, and its score."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    candidates = _candidates(lines)
    squashed_text = f" {_squash(text)} "
    best_course: Course | None = None
    best_line: str | None = None
    best_score = 0.0

    for course in courses:
        code = _squash(course.code)
        if code and f" {code} " in squashed_text:
            return course, course.title, course.code, 0.98
        title = _squash(course.title)
        if title and f" {title} " in squashed_text:
            return course, course.title, course.code, 0.95

    for course in courses:
        title = _squash(course.title)
        if not title:
            continue
        for candidate in candidates:
            score = SequenceMatcher(None, _squash(candidate), title).ratio()
            if len(title) >= 8 and title in _squash(candidate):
                score = max(score, 0.9)
            if score > best_score:
                best_course, best_line, best_score = course, candidate, score

    return best_course, best_line, best_course.code if best_course else None, best_score


def _fallback_title(text: str) -> str | None:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    for line in lines:
        if "course" in line.lower() and len(line) >= 6:
            return " ".join(line.split())
    for line in lines:
        if len(line) >= 8:
            return " ".join(line.split())
    return None


def _detect_code(text: str) -> str | None:
    for line in text.splitlines():
        if "course" not in line.lower():
            continue
        match = _CODE_PATTERN.search(line)
        if match:
            return f"{match[1]}-{match[2]}"
    return None


def parse_certificate(text: str, courses: Sequence[Course]) -> ParsedCertificate:
    """Derive a draft course record from OCR text without any side effects."""
    warnings: list[str] = []

    matched, matched_line, matched_code, score = _match_course(text, courses)
    matched = matched if score >= MATCH_THRESHOLD else None
    if matched is None:
        warnings.append(
            "No course in the catalogue matched this scan confidently; choose the "
            "course during review."
        )
        course_title = _fallback_title(text)
        course_code = _detect_code(text)
        matched_id = None
        matched_title = None
        matched_code = None
        confidence = round(score, 3)
    else:
        course_title = matched_line or matched.title
        course_code = matched.code
        matched_id = matched.id
        matched_title = matched.title
        confidence = round(score, 3)

    completion_date, date_warning = _extract_date(text)
    if date_warning:
        warnings.append(date_warning)
    if completion_date is None:
        warnings.append(
            "No completion date was detected; enter the date printed on the "
            "certificate before saving."
        )

    grade = _extract_grade(text)

    return ParsedCertificate(
        course_title=course_title,
        course_code=course_code,
        completion_date=completion_date,
        grade=grade,
        matched_course_id=matched_id,
        matched_course_code=matched_code,
        matched_course_title=matched_title,
        match_confidence=confidence,
        warnings=tuple(warnings),
    )


__all__ = [
    "IMAGE_CONTENT_TYPES",
    "IMAGE_EXTENSIONS",
    "MATCH_THRESHOLD",
    "OCR_ENGINE",
    "OcrError",
    "OcrResult",
    "OcrTimeout",
    "OcrUnavailable",
    "OcrUnsupportedFile",
    "ParsedCertificate",
    "extract_text",
    "parse_certificate",
]
