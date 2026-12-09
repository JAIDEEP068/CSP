"""Recurrence presets and next-occurrence calculation preserving local wall time."""
from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Optional

from dateutil.relativedelta import relativedelta


class RecurrencePreset:
    NONE = ""
    DAILY = "daily"
    WEEKDAYS = "weekdays"
    WEEKLY = "weekly"
    MONTHLY = "monthly"

    @classmethod
    def all(cls) -> list[str]:
        return [cls.NONE, cls.DAILY, cls.WEEKDAYS, cls.WEEKLY, cls.MONTHLY]

    @classmethod
    def label(cls, value: str) -> str:
        labels = {
            cls.NONE: "None",
            cls.DAILY: "Daily",
            cls.WEEKDAYS: "Weekdays (Mon-Fri)",
            cls.WEEKLY: "Weekly",
            cls.MONTHLY: "Monthly",
        }
        return labels.get(value, "None")


RECURRENCE_PRESETS = RecurrencePreset.all()


def next_occurrence(
    current: datetime,
    preset: str,
    *,
    until: Optional[date] = None,
) -> Optional[datetime]:
    """Compute the next occurrence preserving local wall time.
    
    Args:
        current: The current occurrence as an aware local datetime.
        preset: One of RecurrencePreset values.
        until: Optional end date (local date). If the next occurrence would be after this, returns None.
    
    Returns:
        The next occurrence as an aware local datetime, or None if past `until`.
    """
    if preset == RecurrencePreset.NONE:
        return None

    if current.tzinfo is None:
        raise ValueError("current must be timezone-aware")

    next_dt: Optional[datetime] = None

    if preset == RecurrencePreset.DAILY:
        next_dt = current + timedelta(days=1)

    elif preset == RecurrencePreset.WEEKDAYS:
        next_dt = current + timedelta(days=1)
        # Skip weekends
        while next_dt.weekday() >= 5:  # 5=Saturday, 6=Sunday
            next_dt += timedelta(days=1)

    elif preset == RecurrencePreset.WEEKLY:
        next_dt = current + timedelta(weeks=1)

    elif preset == RecurrencePreset.MONTHLY:
        # Preserve day of month, clamp to month end (e.g., Jan 31 -> Feb 28/29)
        next_dt = current + relativedelta(months=1)

    else:
        return None

    if until is not None:
        if next_dt.date() > until:
            return None

    return next_dt


def create_recurrence_rrule(preset: str, start_date: date, until: Optional[date] = None) -> str:
    """Generate an RRULE string for the given preset.
    
    This is stored in the database for reference; the actual next-occurrence
    logic uses next_occurrence() above to preserve wall time.
    """
    if preset == RecurrencePreset.NONE:
        return ""
    
    freq_map = {
        RecurrencePreset.DAILY: "DAILY",
        RecurrencePreset.WEEKDAYS: "WEEKLY;BYDAY=MO,TU,WE,TH,FR",
        RecurrencePreset.WEEKLY: "WEEKLY",
        RecurrencePreset.MONTHLY: "MONTHLY",
    }
    rrule = f"FREQ={freq_map[preset]}"
    if until:
        rrule += f";UNTIL={until.strftime('%Y%m%dT%H%M%S')}"
    return rrule