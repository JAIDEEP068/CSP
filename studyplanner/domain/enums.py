"""Enumerations and constants for the domain layer."""
from __future__ import annotations

from enum import Enum


class Category(str, Enum):
    LEARNING = "learning"
    PROBLEMS = "problems"
    REVISION = "revision"
    MOCK_TEST = "mock_test"
    ASSIGNMENT = "assignment"
    PROJECT = "project"
    INTERVIEW = "interview"
    PERSONAL = "personal"

    @classmethod
    def all(cls) -> list[str]:
        return [c.value for c in cls]

    @classmethod
    def progress_affecting(cls) -> list[str]:
        """Categories that affect topic progress."""
        return [cls.LEARNING.value, cls.PROBLEMS.value, cls.ASSIGNMENT.value, cls.PROJECT.value]


class Status(str, Enum):
    NOT_STARTED = "not_started"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    SKIPPED = "skipped"

    @classmethod
    def all(cls) -> list[str]:
        return [s.value for s in cls]

    @classmethod
    def kanban_order(cls) -> list[str]:
        return [cls.NOT_STARTED.value, cls.IN_PROGRESS.value, cls.COMPLETED.value, cls.SKIPPED.value]


class Priority(int, Enum):
    HIGH = 1
    MEDIUM = 2
    LOW = 3

    @classmethod
    def all(cls) -> list[int]:
        return [p.value for p in cls]

    @classmethod
    def label(cls, value: int) -> str:
        mapping = {1: "High", 2: "Medium", 3: "Low"}
        return mapping.get(value, "Medium")


class GoalType(str, Enum):
    EXAM = "exam"
    CAREER = "career"
    INTERNSHIP = "internship"
    PLACEMENT = "placement"
    CUSTOM = "custom"

    @classmethod
    def all(cls) -> list[str]:
        return [g.value for g in cls]


CATEGORIES = Category.all()
STATUSES = Status.all()
PRIORITIES = Priority.all()
GOAL_TYPES = GoalType.all()

PROGRESS_CATEGORIES = Category.progress_affecting()
KANBAN_STATUSES = Status.kanban_order()