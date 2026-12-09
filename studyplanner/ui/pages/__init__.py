"""UI pages package exports."""
from __future__ import annotations

from studyplanner.ui.pages.activities import ActivitiesPage
from studyplanner.ui.pages.base import Page, StagePage
from studyplanner.ui.pages.dashboard import DashboardPage
from studyplanner.ui.pages.goals import GoalsPage
from studyplanner.ui.pages.settings import SettingsPage

__all__ = [
    "Page",
    "StagePage",
    "DashboardPage",
    "SettingsPage",
    "ActivitiesPage",
    "GoalsPage",
]