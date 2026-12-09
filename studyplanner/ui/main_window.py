from __future__ import annotations

import base64
import logging

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (QButtonGroup, QComboBox, QFrame, QHBoxLayout, QMainWindow, QPushButton,
                                QStackedWidget, QVBoxLayout, QWidget)

from studyplanner import __version__
from studyplanner.app.context import AppContext
from studyplanner.app.paths import AppPaths
from studyplanner.ui.pages.base import Page, StagePage
from studyplanner.ui.pages.dashboard import DashboardPage
from studyplanner.ui.pages.settings import SettingsPage
from studyplanner.ui.theme import ThemeManager
from studyplanner.ui.widgets.common import label

log = logging.getLogger(__name__)

# (key, sidebar label, stage that delivers it)
NAV = [
    ("dashboard", "Dashboard", 1),
    ("activities", "My Activities", 2),
    ("planner", "AI Study Planner", 4),
    ("calendar", "Calendar", 5),
    ("focus", "Focus Timer", 6),
    ("goals", "My Syllabi / Goals", 2),
    ("analytics", "Analytics", 7),
    ("assistant", "Study Assistant", 3),
    ("settings", "Settings", 1),
]

STAGE_PAGES = {
    "activities": ("My Activities", "Tasks across subjects, topics and categories.", 2,
                   "Create, edit and reschedule activities with list, calendar and kanban views."),
    "planner": ("AI Study Planner", "Roadmaps, schedules and dynamic replanning.", 4,
                "Generate day-wise and week-wise plans and replan when you miss work."),
    "calendar": ("Calendar", "Study sessions, exams, deadlines and reminders.", 5,
                 "Monthly, weekly and daily views with drag-and-drop and optional Google Calendar sync."),
    "focus": ("Focus Timer", "Pomodoro, custom timers and a stopwatch.", 6,
              "Record focus sessions against activities and feed them into analytics."),
    "goals": ("My Syllabi / Goals", "One workspace per preparation goal.", 2,
              "Create goals such as GATE ME 2027 with separate syllabus, activities and progress."),
    "analytics": ("Analytics", "Consistency, progress and insights.", 7,
                  "Charts for study hours, planned vs actual time, mock tests and weak subjects."),
    "assistant": ("Study Assistant", "Ask questions and clarify doubts.", 3,
                  "Chat with an OmniRoute model once an API key is configured."),
}


class MainWindow(QMainWindow):
    def __init__(self, ctx: AppContext, theme: ThemeManager, paths: AppPaths):
        super().__init__()
        self.ctx = ctx
        self.settings = ctx.settings
        self.setWindowTitle("StudyPlanner")
        self.resize(1180, 760)
        self.setMinimumSize(900, 600)

        central = QWidget()
        self.setCentralWidget(central)
        outer = QHBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # Sidebar
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(230)
        sb = QVBoxLayout(sidebar)
        sb.setContentsMargins(12, 16, 12, 12)
        sb.setSpacing(2)
        sb.addWidget(label("StudyPlanner", "brand"))
        sb.addSpacing(4)

        # Active goal combo
        self.goal_combo = QComboBox()
        self.goal_combo.setToolTip("Active preparation goal")
        self.goal_combo.currentIndexChanged.connect(self._on_goal_changed)
        sb.addWidget(self.goal_combo)
        sb.addSpacing(10)

        self.stack = QStackedWidget()
        self.pages: dict[str, Page] = {}
        self.buttons: dict[str, QPushButton] = {}
        group = QButtonGroup(self)
        group.setExclusive(True)

        for i, (key, text, _stage) in enumerate(NAV):
            if key == "settings":
                sb.addStretch(1)
                sep = QFrame()
                sep.setObjectName("sep")
                sb.addWidget(sep)
                sb.addSpacing(6)
            btn = QPushButton(text)
            btn.setProperty("nav", True)
            btn.setCheckable(True)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setToolTip(f"{text}  (Ctrl+{i + 1})")
            btn.clicked.connect(lambda _=False, k=key: self.navigate(k))
            group.addButton(btn)
            sb.addWidget(btn)
            self.buttons[key] = btn
            QShortcut(QKeySequence(f"Ctrl+{i + 1}"), self, activated=lambda k=key: self.navigate(k))

            if key == "dashboard":
                page: Page = DashboardPage(self.ctx)
            elif key == "settings":
                page = SettingsPage(self.settings, theme, paths)
            elif key == "activities":
                from studyplanner.ui.pages.activities import ActivitiesPage
                page = ActivitiesPage(self.ctx)
            elif key == "goals":
                from studyplanner.ui.pages.goals import GoalsPage
                page = GoalsPage(self.ctx)
            else:
                title, sub, stage, blurb = STAGE_PAGES[key]
                page = StagePage(key, title, sub, stage, blurb)
            page.key = key
            self.pages[key] = page
            self.stack.addWidget(page)

        sb.addWidget(label(f"v{__version__}", "version"))
        outer.addWidget(sidebar)
        outer.addWidget(self.stack, 1)

        # Connect context signals
        self.ctx.changed.connect(self._on_context_changed)
        self.ctx.navigate_requested.connect(self.navigate)

        geo = self.settings.get("window_geometry")
        if geo:
            self.restoreGeometry(QByteArray(base64.b64decode(geo)))
        start = self.settings.get("last_page")
        self.navigate(start if start in self.pages else "dashboard", remember=False)

        # Initial goal combo population
        self._refresh_goal_combo()

    def _refresh_goal_combo(self) -> None:
        current_id = self.ctx.current_goal_id
        self.goal_combo.blockSignals(True)
        self.goal_combo.clear()
        goals = self.ctx.goals.list(include_archived=False)
        for g in goals:
            self.goal_combo.addItem(g.name, g.id)
        # Select current
        idx = self.goal_combo.findData(current_id)
        if idx >= 0:
            self.goal_combo.setCurrentIndex(idx)
        elif self.goal_combo.count() > 0:
            self.goal_combo.setCurrentIndex(0)
            self.ctx.set_current_goal(self.goal_combo.currentData())
        self.goal_combo.blockSignals(False)

    def _on_goal_changed(self, index: int) -> None:
        if index < 0:
            return
        goal_id = self.goal_combo.currentData()
        if self.ctx.set_current_goal(goal_id):
            # Refresh all pages
            for page in self.pages.values():
                if hasattr(page, "on_goal_changed"):
                    page.on_goal_changed()
            self.ctx.notify()

    def _on_context_changed(self) -> None:
        # Refresh goal combo if goals list changed
        self._refresh_goal_combo()
        # Refresh current page
        current = self.stack.currentWidget()
        if hasattr(current, "on_show"):
            current.on_show()

    def navigate(self, key: str, remember: bool = True) -> None:
        page = self.pages[key]
        self.stack.setCurrentWidget(page)
        self.buttons[key].setChecked(True)
        page.on_show()
        if remember:
            self.settings.set("last_page", key)

    @property
    def current_key(self) -> str:
        return self.stack.currentWidget().key

    def closeEvent(self, event) -> None:
        self.settings.set("window_geometry", base64.b64encode(bytes(self.saveGeometry())).decode("ascii"))
        super().closeEvent(event)