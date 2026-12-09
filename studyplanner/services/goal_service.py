"""Goal service: CRUD, archive/restore, delete with validation."""
from __future__ import annotations

from datetime import date
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from studyplanner.db.models import Goal
from studyplanner.db.session import Database
from studyplanner.domain.enums import GOAL_TYPES


class GoalValidationError(ValueError):
    """Raised when goal validation fails."""
    pass


class GoalService:
    def __init__(self, db: Database):
        self._db = db

    def list(self, include_archived: bool = False) -> list[Goal]:
        with self._db.session_scope() as s:
            stmt = select(Goal).order_by(Goal.created_at.desc())
            if not include_archived:
                stmt = stmt.where(Goal.status == "active")
            return list(s.scalars(stmt).all())

    def get(self, goal_id: int) -> Optional[Goal]:
        with self._db.session_scope() as s:
            return s.get(Goal, goal_id)

    def create(
        self,
        name: str,
        goal_type: str = "custom",
        description: str = "",
        syllabus_text: str = "",
        deadline: Optional[date] = None,
        daily_hours: float = 2.0,
        color: str = "#7c83ff",
    ) -> Goal:
        self._validate(name, goal_type, daily_hours)
        with self._db.session_scope() as s:
            goal = Goal(
                name=name.strip(),
                type=goal_type,
                description=description.strip(),
                syllabus_text=syllabus_text.strip(),
                deadline=deadline,
                daily_hours=daily_hours,
                color=color,
                status="active",
            )
            s.add(goal)
            s.flush()
            return goal

    def update(
        self,
        goal_id: int,
        *,
        name: Optional[str] = None,
        goal_type: Optional[str] = None,
        description: Optional[str] = None,
        syllabus_text: Optional[str] = None,
        deadline: Optional[date] = None,
        daily_hours: Optional[float] = None,
        color: Optional[str] = None,
    ) -> Goal:
        with self._db.session_scope() as s:
            goal = s.get(Goal, goal_id)
            if goal is None:
                raise GoalValidationError(f"Goal {goal_id} not found")
            if name is not None:
                goal.name = name.strip()
            if goal_type is not None:
                if goal_type not in GOAL_TYPES:
                    raise GoalValidationError(f"Invalid goal type: {goal_type}")
                goal.type = goal_type
            if description is not None:
                goal.description = description.strip()
            if syllabus_text is not None:
                goal.syllabus_text = syllabus_text.strip()
            if deadline is not None:
                goal.deadline = deadline
            if daily_hours is not None:
                if not (0 <= daily_hours <= 16):
                    raise GoalValidationError("daily_hours must be between 0 and 16")
                goal.daily_hours = daily_hours
            if color is not None:
                goal.color = color
            return goal

    def archive(self, goal_id: int) -> Goal:
        with self._db.session_scope() as s:
            goal = s.get(Goal, goal_id)
            if goal is None:
                raise GoalValidationError(f"Goal {goal_id} not found")
            goal.status = "archived"
            return goal

    def restore(self, goal_id: int) -> Goal:
        with self._db.session_scope() as s:
            goal = s.get(Goal, goal_id)
            if goal is None:
                raise GoalValidationError(f"Goal {goal_id} not found")
            goal.status = "active"
            return goal

    def delete(self, goal_id: int) -> None:
        """Delete a goal. Cascades to all goal-owned data via FK."""
        with self._db.session_scope() as s:
            goal = s.get(Goal, goal_id)
            if goal is None:
                raise GoalValidationError(f"Goal {goal_id} not found")
            s.delete(goal)

    def _validate(self, name: str, goal_type: str, daily_hours: float) -> None:
        if not name or not name.strip():
            raise GoalValidationError("Name is required")
        if goal_type not in GOAL_TYPES:
            raise GoalValidationError(f"Invalid goal type: {goal_type}")
        if not (0 <= daily_hours <= 16):
            raise GoalValidationError("daily_hours must be between 0 and 16")