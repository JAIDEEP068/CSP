"""Timezone utilities: all stored datetimes are naive UTC; UI converts to local time."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone


def to_utc_naive(dt: datetime) -> datetime:
    """Convert an aware or naive local datetime to naive UTC.
    
    If dt is naive, it's assumed to be local time.
    If dt is aware, it's converted to UTC.
    Returns a naive datetime representing UTC.
    """
    if dt.tzinfo is None:
        # Naive -> assume local time, convert to UTC
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    else:
        # Aware -> convert to UTC and make naive
        return dt.astimezone(timezone.utc).replace(tzinfo=None)


def from_utc_naive(dt: datetime) -> datetime:
    """Convert a naive UTC datetime to an aware local datetime.
    
    Returns an aware datetime in the system's local timezone.
    """
    if dt.tzinfo is not None:
        raise ValueError("Expected naive UTC datetime")
    return dt.replace(tzinfo=timezone.utc).astimezone()


def now_utc_naive() -> datetime:
    """Current time as naive UTC."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def now_local_aware() -> datetime:
    """Current time as aware local datetime."""
    return datetime.now().astimezone()


def date_to_utc_range(local_date: datetime.date) -> tuple[datetime, datetime]:
    """Convert a local date to (start_utc, end_exclusive_utc) as naive UTC datetimes."""
    start_local = datetime.combine(local_date, datetime.min.time()).astimezone()
    end_local = start_local + timedelta(days=1)
    return (
        start_local.astimezone(timezone.utc).replace(tzinfo=None),
        end_local.astimezone(timezone.utc).replace(tzinfo=None),
    )


def utc_naive_to_local_str(dt: datetime | None, fmt: str = "%Y-%m-%d %H:%M") -> str:
    """Format a naive UTC datetime as local string for display."""
    if dt is None:
        return ""
    return from_utc_naive(dt).strftime(fmt)


def utc_naive_to_local_date_str(dt: datetime | None, fmt: str = "%Y-%m-%d") -> str:
    """Format a naive UTC datetime as local date string for display."""
    if dt is None:
        return ""
    return from_utc_naive(dt).strftime(fmt)