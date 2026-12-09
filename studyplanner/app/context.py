"""AppContext: central QObject holding DB, settings, services, current goal, and signals."""
from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QObject, Signal

from studyplanner.db.session import Database
from studyplanner.services.activity_service import ActivityService
from studyplanner.services.goal_service import GoalService
from studyplanner.services.progress_service import ProgressService
from studyplanner.services.settings_service import SettingsService
from studyplanner.services.syllabus_service import SyllabusService


class AppContext(QObject):
    """Central application context shared by all UI components."""
    
    changed = Signal()  # Generic change notification
    navigate_requested = Signal(str)  # Request navigation to a page key

    def __init__(self, db: Database, settings: SettingsService, paths):
        super().__init__()
        self._db = db
        self._settings = settings
        self._paths = paths

        # Initialize services
        self.goals = GoalService(db)
        self.syllabus = SyllabusService(db)
        self.activities = ActivityService(db, self.syllabus)
        self.progress = ProgressService(db)

        # Current goal management
        self._current_goal_id: Optional[int] = None
        self._load_current_goal()

    @property
    def db(self) -> Database:
        return self._db

    @property
    def settings(self) -> SettingsService:
        return self._settings

    @property
    def paths(self):
        return self._paths

    @property
    def current_goal_id(self) -> Optional[int]:
        return self._current_goal_id

    def _load_current_goal(self) -> None:
        """Load current goal from settings, fall back to first active goal."""
        saved = self._settings.get("current_goal_id")
        if saved:
            try:
                goal_id = int(saved)
                goal = self.goals.get(goal_id)
                if goal and goal.status == "active":
                    self._current_goal_id = goal_id
                    return
            except (ValueError, TypeError):
                pass
        # Fallback: first active goal
        active = self.goals.list(include_archived=False)
        if active:
            self._current_goal_id = active[0].id
            self._settings.set("current_goal_id", str(self._current_goal_id))

    def set_current_goal(self, goal_id: Optional[int]) -> bool:
        """Set the active goal. Returns True if changed."""
        if goal_id == self._current_goal_id:
            return False
        if goal_id is not None:
            goal = self.goals.get(goal_id)
            if not goal or goal.status != "active":
                return False
        self._current_goal_id = goal_id
        if goal_id is not None:
            self._settings.set("current_goal_id", str(goal_id))
        else:
            self._settings.set("current_goal_id", "")
        self.changed.emit()
        return True

    def notify(self) -> None:
        """Emit generic change signal for UI refresh."""
        self.changed.emit()

    def get_current_goal(self):
        """Get the current goal object."""
        if self._current_goal_id is None:
            return None
        return self.goals.get(self._current_goal_id)