"""Tests for domain enums, timeutil, and recurrence."""
from __future__ import annotations

from datetime import datetime, date, timezone, timedelta

import pytest

from studyplanner.domain.enums import Category, Status, Priority, GoalType, CATEGORIES, STATUSES, PRIORITIES, GOAL_TYPES
from studyplanner.domain.timeutil import to_utc_naive, from_utc_naive, now_utc_naive, utc_naive_to_local_str
from studyplanner.domain.recurrence import next_occurrence, RecurrencePreset, RECURRENCE_PRESETS, create_recurrence_rrule


class TestEnums:
    def test_categories(self):
        assert Category.LEARNING.value == "learning"
        assert Category.PROBLEMS.value == "problems"
        assert Category.REVISION.value == "revision"
        assert Category.MOCK_TEST.value == "mock_test"
        assert Category.ASSIGNMENT.value == "assignment"
        assert Category.PROJECT.value == "project"
        assert Category.INTERVIEW.value == "interview"
        assert Category.PERSONAL.value == "personal"
        assert len(CATEGORIES) == 8

    def test_progress_affecting_categories(self):
        prog = Category.progress_affecting()
        assert "learning" in prog
        assert "problems" in prog
        assert "assignment" in prog
        assert "project" in prog
        assert "revision" not in prog
        assert "mock_test" not in prog

    def test_statuses(self):
        assert Status.NOT_STARTED.value == "not_started"
        assert Status.IN_PROGRESS.value == "in_progress"
        assert Status.COMPLETED.value == "completed"
        assert Status.SKIPPED.value == "skipped"
        assert len(STATUSES) == 4

    def test_kanban_order(self):
        order = Status.kanban_order()
        assert order == ["not_started", "in_progress", "completed", "skipped"]

    def test_priorities(self):
        assert Priority.HIGH == 1
        assert Priority.MEDIUM == 2
        assert Priority.LOW == 3
        assert Priority.label(1) == "High"
        assert Priority.label(2) == "Medium"
        assert Priority.label(3) == "Low"
        assert len(PRIORITIES) == 3

    def test_goal_types(self):
        assert GoalType.EXAM.value == "exam"
        assert GoalType.CAREER.value == "career"
        assert GoalType.INTERNSHIP.value == "internship"
        assert GoalType.PLACEMENT.value == "placement"
        assert GoalType.CUSTOM.value == "custom"
        assert len(GOAL_TYPES) == 5


class TestTimeUtil:
    def test_to_utc_naive_from_aware(self):
        # Create an aware datetime in a known timezone
        dt = datetime(2026, 6, 15, 12, 0, tzinfo=timezone.utc)
        result = to_utc_naive(dt)
        assert result.tzinfo is None
        assert result == datetime(2026, 6, 15, 12, 0)

    def test_to_utc_naive_from_naive(self):
        # Naive is treated as local time
        dt = datetime(2026, 6, 15, 12, 0)
        result = to_utc_naive(dt)
        assert result.tzinfo is None

    def test_from_utc_naive(self):
        dt = datetime(2026, 6, 15, 12, 0)
        result = from_utc_naive(dt)
        assert result.tzinfo is not None

    def test_utc_naive_to_local_str(self):
        dt = datetime(2026, 6, 15, 12, 0)
        result = utc_naive_to_local_str(dt)
        assert "2026-06-15" in result


class TestRecurrence:
    def test_presets(self):
        assert RecurrencePreset.NONE == ""
        assert RecurrencePreset.DAILY == "daily"
        assert RecurrencePreset.WEEKDAYS == "weekdays"
        assert RecurrencePreset.WEEKLY == "weekly"
        assert RecurrencePreset.MONTHLY == "monthly"
        assert len(RECURRENCE_PRESETS) == 5

    def test_next_occurrence_daily(self):
        base = datetime(2026, 6, 15, 10, 0).astimezone()
        next_dt = next_occurrence(base, RecurrencePreset.DAILY)
        assert next_dt is not None
        assert next_dt.date() == date(2026, 6, 16)
        assert next_dt.hour == 10
        assert next_dt.minute == 0

    def test_next_occurrence_weekly(self):
        base = datetime(2026, 6, 15, 10, 0).astimezone()  # Monday
        next_dt = next_occurrence(base, RecurrencePreset.WEEKLY)
        assert next_dt is not None
        assert next_dt.date() == date(2026, 6, 22)  # Next Monday

    def test_next_occurrence_monthly(self):
        base = datetime(2026, 6, 15, 10, 0).astimezone()
        next_dt = next_occurrence(base, RecurrencePreset.MONTHLY)
        assert next_dt is not None
        assert next_dt.date() == date(2026, 7, 15)
        assert next_dt.hour == 10

    def test_next_occurrence_monthly_end_of_month_clamp(self):
        # Jan 31 -> Feb 28 (or 29)
        base = datetime(2026, 1, 31, 10, 0).astimezone()
        next_dt = next_occurrence(base, RecurrencePreset.MONTHLY)
        assert next_dt is not None
        assert next_dt.month == 2
        assert next_dt.day in (28, 29)  # 2026 is not leap year, so 28

    def test_next_occurrence_weekdays_skips_weekend(self):
        # Friday -> Monday
        base = datetime(2026, 6, 19, 10, 0).astimezone()  # Friday
        next_dt = next_occurrence(base, RecurrencePreset.WEEKDAYS)
        assert next_dt is not None
        assert next_dt.date() == date(2026, 6, 22)  # Monday

        # Saturday -> Monday
        base = datetime(2026, 6, 20, 10, 0).astimezone()  # Saturday
        next_dt = next_occurrence(base, RecurrencePreset.WEEKDAYS)
        assert next_dt is not None
        assert next_dt.date() == date(2026, 6, 22)  # Monday

    def test_next_occurrence_until(self):
        base = datetime(2026, 6, 15, 10, 0).astimezone()
        next_dt = next_occurrence(base, RecurrencePreset.DAILY, until=date(2026, 6, 15))
        assert next_dt is None  # Next would be 16th, past until

    def test_create_recurrence_rrule(self):
        rrule = create_recurrence_rrule(RecurrencePreset.DAILY, date(2026, 6, 15))
        assert "FREQ=DAILY" in rrule
        rrule = create_recurrence_rrule(RecurrencePreset.WEEKLY, date(2026, 6, 15), until=date(2026, 12, 31))
        assert "FREQ=WEEKLY" in rrule
        assert "UNTIL=20261231" in rrule