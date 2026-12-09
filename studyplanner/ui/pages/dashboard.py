"""Dashboard page: real data overview with goal info, today summary, streak, progress, upcoming."""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QProgressBar, QPushButton, QVBoxLayout

from studyplanner.app.context import AppContext
from studyplanner.domain.timeutil import from_utc_naive, utc_naive_to_local_str
from studyplanner.ui.pages.base import Page
from studyplanner.ui.widgets.common import Card, label


def greeting(hour: int) -> str:
    return "Good morning" if hour < 12 else "Good afternoon" if hour < 18 else "Good evening"


class DashboardPage(Page):
    key = "dashboard"

    def __init__(self, ctx: AppContext):
        super().__init__("Dashboard", "A quick overview of your preparation.")
        self.ctx = ctx

        # Greeting card
        card = Card()
        self.greet = label("", "muted")
        self.day = label("", "hero")
        self.date = label("", "muted")
        for w in (self.greet, self.day, self.date):
            card.layout_.addWidget(w)
        self.body.addWidget(card)

        # Goal info card
        self.goal_card = Card()
        self.goal_name = label("", "h2")
        self.goal_deadline = label("", "muted")
        self.goal_daily = label("", "muted")
        self.goal_card.layout_.addWidget(self.goal_name)
        self.goal_card.layout_.addWidget(self.goal_deadline)
        self.goal_card.layout_.addWidget(self.goal_daily)
        self.body.addWidget(self.goal_card)

        # Today summary card
        self.today_card = Card()
        self.today_card.layout_.addWidget(label("Today", "h2"))
        self.today_done = label("", "muted")
        self.today_pending = label("", "muted")
        self.today_planned = label("", "muted")
        self.today_streak = label("", "muted")
        for w in (self.today_done, self.today_pending, self.today_planned, self.today_streak):
            self.today_card.layout_.addWidget(w)
        self.body.addWidget(self.today_card)

        # Syllabus progress card
        self.progress_card = Card()
        self.progress_card.layout_.addWidget(label("Syllabus Progress", "h2"))
        self.overall_progress = QProgressBar()
        self.overall_progress.setTextVisible(True)
        self.overall_progress.setFormat("Overall: %p%")
        self.progress_card.layout_.addWidget(self.overall_progress)
        self.subject_progress_layout = QVBoxLayout()
        self.progress_card.layout_.addLayout(self.subject_progress_layout)
        self.body.addWidget(self.progress_card)

        # Upcoming activities card
        self.upcoming_card = Card()
        self.upcoming_card.layout_.addWidget(label("Upcoming", "h2"))
        self.upcoming_layout = QVBoxLayout()
        self.upcoming_card.layout_.addLayout(self.upcoming_layout)
        self.body.addWidget(self.upcoming_card)

        # Empty state card (shown when no goal)
        self.empty_card = Card()
        self.empty_card.layout_.addWidget(label("No preparation goal yet", "h2"))
        self.empty_card.layout_.addWidget(label(
            "Create a goal to start tracking your preparation. Click below to create your first goal.",
            "muted", wrap=True))
        self.btn_create_goal = QPushButton("Create Goal")
        self.btn_create_goal.setObjectName("primary")
        self.btn_create_goal.clicked.connect(self._create_goal)
        self.empty_card.layout_.addWidget(self.btn_create_goal)
        self.body.addWidget(self.empty_card)

        self.refresh()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh)
        self._timer.start(60_000)

        # Listen for context changes
        self.ctx.changed.connect(self.refresh)

    def _create_goal(self) -> None:
        self.ctx.navigate_requested.emit("goals")

    def on_show(self) -> None:
        self.refresh()

    def refresh(self) -> None:
        now = datetime.now()
        self.greet.setText(greeting(now.hour))
        self.day.setText(now.strftime("%A"))
        self.date.setText(f"{now.day} {now.strftime('%B %Y')}")

        goal = self.ctx.get_current_goal()
        if goal is None:
            self.goal_card.hide()
            self.today_card.hide()
            self.progress_card.hide()
            self.upcoming_card.hide()
            self.empty_card.show()
            return

        self.goal_card.show()
        self.today_card.show()
        self.progress_card.show()
        self.upcoming_card.show()
        self.empty_card.hide()

        # Goal info
        self.goal_name.setText(goal.name)
        deadline_str = ""
        if goal.deadline:
            days = (goal.deadline - now.date()).days
            if days > 0:
                deadline_str = f"Deadline: {goal.deadline} ({days} days left)"
            elif days == 0:
                deadline_str = "Deadline: TODAY!"
            else:
                deadline_str = f"Deadline passed: {goal.deadline} ({abs(days)} days ago)"
        else:
            deadline_str = "No deadline set"
        self.goal_deadline.setText(deadline_str)
        self.goal_daily.setText(f"Daily target: {goal.daily_hours:.1f} hours")

        # Today summary
        today_summary = self.ctx.progress.today_summary(goal.id)
        self.today_done.setText(f"✅ Done: {today_summary['done_count']} activities ({today_summary['done_minutes']} min est.)")
        self.today_pending.setText(f"⏳ Pending: {today_summary['pending_count']} activities")
        self.today_planned.setText(f"📋 Planned: {today_summary['planned_minutes']} minutes")
        streak = self.ctx.progress.streak(goal.id)
        self.today_streak.setText(f"🔥 Streak: {streak} day{'s' if streak != 1 else ''}")

        # Overall progress
        overall = self.ctx.progress.overall_goal_progress(goal.id)
        self.overall_progress.setValue(int(overall))

        # Subject progress bars
        # Clear existing
        while self.subject_progress_layout.count():
            item = self.subject_progress_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        subjects = self.ctx.progress.subject_progress(goal.id)
        for sub in subjects:
            row = QHBoxLayout()
            name = QLabel(f"{sub['subject_name']}: {sub['completed_topics']}/{sub['total_topics']} topics")
            name.setMinimumWidth(200)
            bar = QProgressBar()
            bar.setValue(int(sub['progress_pct']))
            bar.setFormat(f"{sub['progress_pct']:.1f}%")
            bar.setMinimumWidth(150)
            row.addWidget(name)
            row.addWidget(bar)
            self.subject_progress_layout.addLayout(row)

        # Upcoming activities
        while self.upcoming_layout.count():
            item = self.upcoming_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        upcoming = self.ctx.progress.upcoming(goal.id, limit=5)
        if upcoming:
            for act in upcoming:
                due_str = ""
                if act.scheduled_start:
                    due_str = f"⏰ {utc_naive_to_local_str(act.scheduled_start, '%m/%d %H:%M')}"
                elif act.due_at:
                    due_str = f"📅 {utc_naive_to_local_str(act.due_at, '%m/%d %H:%M')}"
                topic_str = f" [{act.topic.name}]" if act.topic else ""
                lbl = QLabel(f"{act.title}{topic_str} — {due_str}")
                lbl.setStyleSheet("padding: 4px;")
                self.upcoming_layout.addWidget(lbl)
        else:
            self.upcoming_layout.addWidget(label("No upcoming activities", "muted"))