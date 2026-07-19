"""Date and time helpers.

All timestamps in Mercato are timezone-aware UTC. Business-day math (used for
delivery estimates) understands weekends but intentionally ignores public
holidays — carriers publish their own holiday calendars and modelling them here
would be misleading.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone


def utcnow() -> datetime:
    """Return the current time as a timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


def to_utc(dt: datetime) -> datetime:
    """Coerce a datetime to UTC, assuming naive datetimes are already UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def is_business_day(day: date) -> bool:
    """Return True for Monday–Friday."""
    return day.weekday() < 5


def add_business_days(start: date, days: int) -> date:
    """Return the date *days* business days after *start*.

    ``add_business_days(friday, 1)`` lands on the following Monday. A value of
    zero returns the start date unchanged.
    """
    if days < 0:
        raise ValueError("days must be non-negative")
    current = start
    remaining = days
    while remaining > 0:
        current = current + timedelta(days=1)
        if is_business_day(current):
            remaining -= 1
    return current


def business_days_between(start: date, end: date) -> int:
    """Count business days in the half-open interval ``(start, end]``."""
    if end < start:
        raise ValueError("end must not be before start")
    count = 0
    current = start
    while current < end:
        current = current + timedelta(days=1)
        if is_business_day(current):
            count += 1
    return count
