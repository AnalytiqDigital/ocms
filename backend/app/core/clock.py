"""The business clock for dates that must follow Nigerian local time.

Timestamps persist in UTC, but "today" in a nomination window, a posting, or a
promotion is a local command-day boundary. A UTC server would otherwise roll
the day over an hour late (or early, west of Greenwich).
"""

from datetime import UTC, date, datetime
from functools import lru_cache
from zoneinfo import ZoneInfo

from app.core.config import get_settings


@lru_cache
def business_timezone() -> ZoneInfo:
    return ZoneInfo(get_settings().business_timezone)


def local_now() -> datetime:
    return datetime.now(business_timezone())


def local_today() -> date:
    return local_now().date()


def to_local(value: datetime) -> datetime:
    """Express a timestamp in the business timezone before taking its date."""
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(business_timezone())
