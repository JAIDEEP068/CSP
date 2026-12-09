"""Activities page: List and Kanban views with full CRUD."""
from __future__ import annotations

from datetime import datetime, date
from typing import Optional

from PySide6.QtCore import Qt, QTimer, QPoint
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QDialogButtonBox, QFormLayout,
                                QHBoxLayout, QHeaderView, QLineEdit, QListWidget, QListWidgetItem,
                                QMenu, QMessageBox, QPushButton, QScrollArea, QSpinBox, QSplitter,
                                QStackedWidget, QTableWidget, QTableWidgetItem, QTextEdit, QVBoxLayout,
                                QWidget, QDoubleSpinBox, QLabel)

from studyplanner.app.context import AppContext
from studyplanner.domain.enums import Category, Status, Priority
from studyplanner.domain.recurrence import RecurrencePreset, RECURRENCE_PRESETS
from studyplanner.domain.timeutil import from_utc_naive, to_utc_naive, utc_naive_to_local_str
from studyplanner.services.activity_service import ActivityValidationError
from studyplanner.services.syllabus_service import SyllabusValidationError
from studyplanner.ui.pages.base import Page
from studyplanner.ui.widgets.common import Card, label


class ActivityDialog(QDialog):
    def __init__(self, parent, ctx: AppContext, activity=None, subjects=None):
        super().__init__(parent)
        self.setWindowTitle("Activity" if activity is None else "Edit Activity")
        self.resize(500, 550)
        self._ctx = ctx
        self._activity = activity

        layout = QVBoxLayout(self)
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignRight)

        self.title = QLineEdit()
        self.title.setPlaceholderText("e.g., Read Chapter 3, Solve 10 problems")
        form.addRow("Title *", self.title)

        self.subject = QComboBox()
        self.subject.addItem("— None —", 0)
        for s in subjects or []:
            self.subject.addItem(s.name, s.id)
        self.subject.currentIndexChanged.connect(self._on_subject_changed)
        form.addRow("Subject", self.subject)

        self.topic = QComboBox()
        self.topic.addItem("— None —", 0)
        form.addRow("Topic", self.topic)

        self.category = QComboBox()
        self.category.addItems(Category.all())
        form.addRow("Category", self.category)

        self.priority = QComboBox()
        for p in Priority.all():
            self.priority.addItem(Priority.label(p), p)
        form.addRow("Priority", self.priority)

        self.status = QComboBox()
        self.status.addItems(Status.all())
        form.addRow("Status", self.status)

        self.due_at = QLineEdit()
        self.due_at.setPlaceholderText("YYYY-MM-DD HH:MM (optional, local time)")
        form.addRow("Due", self.due_at)

        self.scheduled_start = QLineEdit()
        self.scheduled_start.setPlaceholderText("YYYY-MM-DD HH:MM (optional, local time)")
        form.addRow("Scheduled start", self.scheduled_start)

        self.est_minutes = QSpinBox()
        self.est_minutes.setRange(0, 10000)
        self.est_minutes.setValue(30)
        self.est_minutes.setSuffix(" min")
        form.addRow("Est. minutes", self.est_minutes)

        self.repeat = QComboBox()
        self.repeat.addItem("None", RecurrencePreset.NONE)
        self.repeat.addItem("Daily", RecurrencePreset.DAILY)
        self.repeat.addItem("Weekdays (Mon-Fri)", RecurrencePreset.WEEKDAYS)
        self.repeat.addItem("Weekly", RecurrencePreset.WEEKLY)
        self.repeat.addItem("Monthly", RecurrencePreset.MONTHLY)
        form.addRow("Repeat", self.repeat)

        self.notes = QTextEdit()
        self.notes.setPlaceholderText("Notes...")
        self.notes.setMaximumHeight(80)
        form.addRow("Notes", self.notes)

        layout.addLayout(form)

        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.accepted.connect(self._on_accept)
        btns.rejected.connect(self.reject)
        layout.addWidget(btns)

        if activity:
            self.title.setText(activity.title)
            if activity.topic_id:
                idx = self.subject.findData(activity.topic.subject_id if hasattr(activity, 'topic') and activity.topic else 0)
                # We'll load topics after subject is selected
                pass
            self.category.setCurrentText(activity.category)
            self.priority.setCurrentData(activity.priority)
            self.status.setCurrentText(activity.status)
            if activity.due_at:
                self.due_at.setText(utc_naive_to_local_str(activity.due_at))
            if activity.scheduled_start:
                self.scheduled_start.setText(utc_naive_to_local_str(activity.scheduled_start))
            self.est_minutes.setValue(activity.est_minutes)
            if activity.recurrence_id:
                # Find the repeat preset
                pass
            self.notes.setPlainText(activity.notes)

        # Load topics for first subject if any
        if self.subject.count() > 1:
            self._on_subject_changed(1)

    def _on_subject_changed(self, index: int) -> None:
        subject_id = self.subject.currentData()
        self.topic.blockSignals(True)
        self.topic.clear()
        self.topic.addItem("— None —", 0)
        if subject_id != 0:
            topics = self._ctx.syllabus.list_topics(self._ctx.current_goal_id, subject_id)
            for t in topics:
                self.topic.addItem(t.name, t.id)
        self.topic.blockSignals(False)

    def _on_accept(self) -> None:
        if not self.title.text().strip():
            QMessageBox.warning(self, "Validation", "Title is required")
            return
        # Parse datetimes
        due_at = None
        if self.due_at.text().strip():
            try:
                due_at = to_utc_naive(datetime.strptime(self.due_at.text().strip(), "%Y-%m-%d %H:%M"))
            except ValueError:
                QMessageBox.warning(self, "Validation", "Due must be YYYY-MM-DD HH:MM")
                return
        scheduled_start = None
        if self.scheduled_start.text().strip():
            try:
                scheduled_start = to_utc_naive(datetime.strptime(self.scheduled_start.text().strip(), "%Y-%m-%d %H:%M"))
            except ValueError:
                QMessageBox.warning(self, "Validation", "Scheduled start must be YYYY-MM-DD HH:MM")
                return
        self.accept()

    def get_data(self) -> dict:
        due_at = None
        if self.due_at.text().strip():
            due_at = to_utc_naive(datetime.strptime(self.due_at.text().strip(), "%Y-%m-%d %H:%M"))
        scheduled_start = None
        if self.scheduled_start.text().strip():
            scheduled_start = to_utc_naive(datetime.strptime(self.scheduled_start.text().strip(), "%Y-%m-%d %H:%M"))
        subject_id = self.subject.currentData()
        topic_id = self.topic.currentData()
        return {
            "title": self.title.text().strip(),
            "topic_id": topic_id if topic_id != 0 else None,
            "category": self.category.currentText(),
            "priority": self.priority.currentData(),
            "status": self.status.currentText(),
            "due_at": due_at,
            "scheduled_start": scheduled_start,
            "est_minutes": self.est_minutes.value(),
            "repeat": self.repeat.currentData(),
            "notes": self.notes.toPlainText().strip(),
        }


class KanbanColumn(QWidget):
    def __init__(self, status: str, ctx: AppContext, parent=None):
        super().__init__(parent)
        self.setProperty("kanban", True)
        self.status = status
        self.ctx = ctx
        self.setAcceptDrops(True)
        self.setMinimumWidth(250)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        # Header
        header = QHBoxLayout()
        title = QLabel(status.replace("_", " ").title())
        title.setStyleSheet("font-weight: 600; font-size: 13px;")
        self.count_label = QLabel("0")
        self.count_label.setStyleSheet("color: #8a909c; font-size: 11px;")
        header.addWidget(title)
        header.addStretch(1)
        header.addWidget(self.count_label)
        layout.addLayout(header)

        # List
        self.list = QListWidget()
        self.list.setSpacing(4)
        self.list.setDragEnabled(True)
        self.list.setDragDropMode(QAbstractItemView.DragDrop)
        self.list.setDefaultDropAction(Qt.MoveAction)
        self.list.setSelectionMode(QAbstractItemView.SingleSelection)
        self.list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self._show_context_menu)
        layout.addWidget(self.list, 1)

    def _show_context_menu(self, pos: QPoint) -> None:
        item = self.list.itemAt(pos)
        if item:
            menu = QMenu(self)
            edit_action = menu.addAction("Edit")
            delete_action = menu.addAction("Delete")
            action = menu.exec(self.list.mapToGlobal(pos))
            if action == edit_action:
                self._edit_item(item)
            elif action == delete_action:
                self._delete_item(item)

    def _edit_item(self, item: QListWidgetItem) -> None:
        activity_id = item.data(Qt.UserRole)
        self.ctx.activities.get(activity_id)  # Ensure it exists
        # Will be handled by parent page
        self.parent()._edit_activity(activity_id)  # type: ignore

    def _delete_item(self, item: QListWidgetItem) -> None:
        activity_id = item.data(Qt.UserRole)
        self.parent()._delete_activity(activity_id)  # type: ignore

    def add_activity(self, activity) -> QListWidgetItem:
        item = QListWidgetItem()
        item.setData(Qt.UserRole, activity.id)
        # Format card text
        due_str = ""
        if activity.due_at:
            due_str = f" 📅 {utc_naive_to_local_str(activity.due_at, '%m/%d %H:%M')}"
        elif activity.scheduled_start:
            due_str = f" ⏰ {utc_naive_to_local_str(activity.scheduled_start, '%m/%d %H:%M')}"
        topic_str = f" [{activity.topic.name}]" if activity.topic else ""
        item.setText(f"{activity.title}{topic_str}{due_str}")
        item.setToolTip(f"Category: {activity.category}\nPriority: {Priority.label(activity.priority)}\nEst: {activity.est_minutes} min\n{activity.notes}")
        self.list.addItem(item)
        return item

    def clear_activities(self) -> None:
        self.list.clear()

    def update_count(self) -> None:
        self.count_label.setText(str(self.list.count()))

    def dragEnterEvent(self, event) -> None:
        event.acceptProposedAction()

    def dragMoveEvent(self, event) -> None:
        event.acceptProposedAction()

    def dropEvent(self, event) -> None:
        source = event.source()
        if isinstance(source, QListWidget):
            item = source.currentItem()
            if item:
                activity_id = item.data(Qt.UserRole)
                # Defer to parent to handle the status change
                QTimer.singleShot(0, lambda: self.parent()._on_kanban_drop(activity_id, self.status))  # type: ignore
        event.acceptProposedAction()


class ActivitiesPage(Page):
    key = "activities"

    def __init__(self, ctx: AppContext):
        super().__init__("My Activities", "Tasks across subjects, topics and categories.")
        self.ctx = ctx
        self._subjects_cache = []
        self._current_view = "list"  # or "kanban"

        # View switcher
        switcher = QHBoxLayout()
        self.btn_list = QPushButton("List")
        self.btn_list.setCheckable(True)
        self.btn_list.setChecked(True)
        self.btn_list.clicked.connect(lambda: self._switch_view("list"))
        self.btn_kanban = QPushButton("Kanban")
        self.btn_kanban.setCheckable(True)
        self.btn_kanban.clicked.connect(lambda: self._switch_view("kanban"))
        switcher.addWidget(self.btn_list)
        switcher.addWidget(self.btn_kanban)
        switcher.addStretch(1)

        # Filters
        self.filter_search = QLineEdit()
        self.filter_search.setPlaceholderText("Search title...")
        self.filter_search.textChanged.connect(self._on_filter_changed)
        self.filter_status = QComboBox()
        self.filter_status.addItem("All statuses", "")
        for s in Status.all():
            self.filter_status.addItem(s.replace("_", " ").title(), s)
        self.filter_status.currentIndexChanged.connect(self._on_filter_changed)
        self.filter_category = QComboBox()
        self.filter_category.addItem("All categories", "")
        for c in Category.all():
            self.filter_category.addItem(c.replace("_", " ").title(), c)
        self.filter_category.currentIndexChanged.connect(self._on_filter_changed)
        self.filter_subject = QComboBox()
        self.filter_subject.addItem("All subjects", 0)
        self.filter_subject.currentIndexChanged.connect(self._on_filter_changed)
        switcher.addWidget(QLabel("Search:"))
        switcher.addWidget(self.filter_search)
        switcher.addWidget(self.filter_status)
        switcher.addWidget(self.filter_category)
        switcher.addWidget(self.filter_subject)

        self.btn_new = QPushButton("New Activity")
        self.btn_new.setObjectName("primary")
        self.btn_new.clicked.connect(self._new_activity)
        switcher.addWidget(self.btn_new)

        self.body.addLayout(switcher)

        # Stacked views
        self.view_stack = QStackedWidget()
        self.body.addWidget(self.view_stack, 1)

        # List view
        self.list_view = QWidget()
        list_layout = QVBoxLayout(self.list_view)
        list_layout.setContentsMargins(0, 0, 0, 0)
        self.table = QTableWidget()
        self.table.setColumnCount(8)
        self.table.setHorizontalHeaderLabels(["Title", "Subject", "Topic", "Category", "Priority", "Status", "Due / Scheduled", "Est."])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._show_table_context_menu)
        self.table.itemDoubleClicked.connect(self._on_table_double_click)
        list_layout.addWidget(self.table)
        self.view_stack.addWidget(self.list_view)

        # Kanban view
        self.kanban_view = QWidget()
        kanban_layout = QHBoxLayout(self.kanban_view)
        kanban_layout.setContentsMargins(0, 0, 0, 0)
        kanban_layout.setSpacing(8)
        self.kanban_columns = {}
        for status in Status.kanban_order():
            col = KanbanColumn(status, ctx, self.kanban_view)
            self.kanban_columns[status] = col
            kanban_layout.addWidget(col, 1)
        self.view_stack.addWidget(self.kanban_view)

        # Connect context signals
        self.ctx.changed.connect(self.refresh)

    def on_show(self) -> None:
        self.refresh()

    def on_goal_changed(self) -> None:
        self.refresh()

    def _switch_view(self, view: str) -> None:
        self._current_view = view
        self.btn_list.setChecked(view == "list")
        self.btn_kanban.setChecked(view == "kanban")
        self.view_stack.setCurrentWidget(self.list_view if view == "list" else self.kanban_view)
        self.refresh()

    def _on_filter_changed(self) -> None:
        self.refresh()

    def refresh(self) -> None:
        goal_id = self.ctx.current_goal_id
        if goal_id is None:
            self.table.setRowCount(0)
            for col in self.kanban_columns.values():
                col.clear_activities()
                col.update_count()
            return

        # Update subject filter
        self._subjects_cache = self.ctx.syllabus.list_subjects(goal_id)
        current_subject = self.filter_subject.currentData()
        self.filter_subject.blockSignals(True)
        self.filter_subject.clear()
        self.filter_subject.addItem("All subjects", 0)
        for s in self._subjects_cache:
            self.filter_subject.addItem(s.name, s.id)
        idx = self.filter_subject.findData(current_subject)
        if idx >= 0:
            self.filter_subject.setCurrentIndex(idx)
        self.filter_subject.blockSignals(False)

        # Get filters
        search = self.filter_search.text().strip() or None
        status = self.filter_status.currentData() or None
        category = self.filter_category.currentData() or None
        subject_id = self.filter_subject.currentData()
        if subject_id == 0:
            subject_id = None

        # Fetch activities
        activities = self.ctx.activities.list(
            goal_id,
            status=status,
            category=category,
            subject_id=subject_id,
            search=search,
            include_completed=True,
        )

        # Populate list view
        self.table.setRowCount(len(activities))
        for row, act in enumerate(activities):
            due_str = ""
            if act.scheduled_start:
                due_str = f"⏰ {utc_naive_to_local_str(act.scheduled_start, '%m/%d %H:%M')}"
            elif act.due_at:
                due_str = f"📅 {utc_naive_to_local_str(act.due_at, '%m/%d %H:%M')}"
            topic_name = act.topic.name if act.topic else ""
            subject_name = act.topic.subject.name if act.topic and act.topic.subject else ""

            self.table.setItem(row, 0, QTableWidgetItem(act.title))
            self.table.setItem(row, 1, QTableWidgetItem(subject_name))
            self.table.setItem(row, 2, QTableWidgetItem(topic_name))
            self.table.setItem(row, 3, QTableWidgetItem(act.category.replace("_", " ").title()))
            self.table.setItem(row, 4, QTableWidgetItem(Priority.label(act.priority)))
            self.table.setItem(row, 5, QTableWidgetItem(act.status.replace("_", " ").title()))
            self.table.setItem(row, 6, QTableWidgetItem(due_str))
            self.table.setItem(row, 7, QTableWidgetItem(f"{act.est_minutes} min"))

            # Store activity ID
            for col in range(8):
                item = self.table.item(row, col)
                if item:
                    item.setData(Qt.UserRole, act.id)

            # Highlight overdue
            if act.due_at and act.status != Status.COMPLETED.value:
                local_due = from_utc_naive(act.due_at)
                if local_due < datetime.now():
                    for col in range(8):
                        item = self.table.item(row, col)
                        if item:
                            item.setForeground(Qt.red)

        # Populate kanban view
        for status, col in self.kanban_columns.items():
            col.clear_activities()
            for act in activities:
                if act.status == status:
                    col.add_activity(act)
            col.update_count()

    def _show_table_context_menu(self, pos) -> None:
        item = self.table.itemAt(pos)
        if not item:
            return
        row = item.row()
        activity_id = self.table.item(row, 0).data(Qt.UserRole)
        menu = QMenu(self)
        edit_action = menu.addAction("Edit")
        status_menu = menu.addMenu("Set status")
        for s in Status.all():
            act = status_menu.addAction(s.replace("_", " ").title())
            act.setData(s)
        reschedule_action = menu.addAction("Reschedule...")
        skip_action = menu.addAction("Skip")
        delete_action = menu.addAction("Delete")
        action = menu.exec(self.table.mapToGlobal(pos))
        if action == edit_action:
            self._edit_activity(activity_id)
        elif action == reschedule_action:
            self._reschedule_activity(activity_id)
        elif action == skip_action:
            self._set_status(activity_id, Status.SKIPPED.value)
        elif action == delete_action:
            self._delete_activity(activity_id)
        elif action.parentWidget() == status_menu:
            self._set_status(activity_id, action.data())

    def _on_table_double_click(self, item) -> None:
        row = item.row()
        activity_id = self.table.item(row, 0).data(Qt.UserRole)
        self._edit_activity(activity_id)

    def _new_activity(self) -> None:
        if self.ctx.current_goal_id is None:
            QMessageBox.information(self, "No goal", "Select or create a goal first.")
            return
        dlg = ActivityDialog(self, self.ctx, subjects=self._subjects_cache)
        if dlg.exec() == QDialog.Accepted:
            data = dlg.get_data()
            try:
                self.ctx.activities.create(self.ctx.current_goal_id, **data)
                self.refresh()
                self.ctx.notify()
            except ActivityValidationError as e:
                QMessageBox.warning(self, "Error", str(e))

    def _edit_activity(self, activity_id: int) -> None:
        activity = self.ctx.activities.get(activity_id)
        if not activity:
            return
        dlg = ActivityDialog(self, self.ctx, activity=activity, subjects=self._subjects_cache)
        if dlg.exec() == QDialog.Accepted:
            data = dlg.get_data()
            try:
                self.ctx.activities.update(activity_id, **data)
                self.refresh()
                self.ctx.notify()
            except ActivityValidationError as e:
                QMessageBox.warning(self, "Error", str(e))

    def _reschedule_activity(self, activity_id: int) -> None:
        activity = self.ctx.activities.get(activity_id)
        if not activity:
            return
        dlg = ActivityDialog(self, self.ctx, activity=activity, subjects=self._subjects_cache)
        if dlg.exec() == QDialog.Accepted:
            data = dlg.get_data()
            try:
                # Only update scheduled_start
                self.ctx.activities.update(activity_id, scheduled_start=data["scheduled_start"])
                self.refresh()
                self.ctx.notify()
            except ActivityValidationError as e:
                QMessageBox.warning(self, "Error", str(e))

    def _set_status(self, activity_id: int, status: str) -> None:
        try:
            self.ctx.activities.set_status(activity_id, status)
            self.refresh()
            self.ctx.notify()
        except ActivityValidationError as e:
            QMessageBox.warning(self, "Error", str(e))

    def _delete_activity(self, activity_id: int) -> None:
        reply = QMessageBox.question(
            self, "Delete Activity",
            "Delete this activity?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            try:
                self.ctx.activities.delete(activity_id)
                self.refresh()
                self.ctx.notify()
            except ActivityValidationError as e:
                QMessageBox.warning(self, "Error", str(e))

    def _on_kanban_drop(self, activity_id: int, new_status: str) -> None:
        try:
            self.ctx.activities.set_status(activity_id, new_status)
            self.refresh()
            self.ctx.notify()
        except ActivityValidationError as e:
            QMessageBox.warning(self, "Error", str(e))