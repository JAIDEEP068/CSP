"""Goals page: goal list with CRUD, syllabus tree with subject/topic management."""
from __future__ import annotations

from datetime import date
from typing import Optional

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QAbstractItemView, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout,
                                QLabel, QLineEdit, QMessageBox, QPushButton, QSplitter, QTreeWidget,
                                QTreeWidgetItem, QVBoxLayout, QWidget, QComboBox, QSpinBox,
                                QDoubleSpinBox, QTextEdit, QCheckBox, QScrollArea)

from studyplanner.app.context import AppContext
from studyplanner.domain.enums import GOAL_TYPES, Status
from studyplanner.services.goal_service import GoalValidationError
from studyplanner.services.syllabus_service import SyllabusValidationError
from studyplanner.ui.pages.base import Page
from studyplanner.ui.widgets.common import Card, label


class GoalDialog(QDialog):
    def __init__(self, parent, goal=None, ctx: AppContext = None):
        super().__init__(parent)
        self.setWindowTitle("Goal" if goal is None else "Edit Goal")
        self.resize(500, 400)
        self._goal = goal
        self._ctx = ctx

        layout = QVBoxLayout(self)
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignRight)

        self.name = QLineEdit()
        self.name.setPlaceholderText("e.g., GATE ME 2027")
        form.addRow("Name *", self.name)

        self.type = QComboBox()
        self.type.addItems(GOAL_TYPES)
        form.addRow("Type", self.type)

        self.deadline = QLineEdit()
        self.deadline.setPlaceholderText("YYYY-MM-DD (optional)")
        form.addRow("Deadline", self.deadline)

        self.daily_hours = QDoubleSpinBox()
        self.daily_hours.setRange(0, 16)
        self.daily_hours.setDecimals(1)
        self.daily_hours.setSingleStep(0.5)
        self.daily_hours.setValue(2.0)
        form.addRow("Daily hours target", self.daily_hours)

        self.description = QTextEdit()
        self.description.setPlaceholderText("Description...")
        self.description.setMaximumHeight(80)
        form.addRow("Description", self.description)

        self.syllabus_text = QTextEdit()
        self.syllabus_text.setPlaceholderText("Paste syllabus here for AI parsing (Stage 3)...")
        self.syllabus_text.setMaximumHeight(100)
        form.addRow("Syllabus text", self.syllabus_text)

        layout.addLayout(form)

        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.accepted.connect(self._on_accept)
        btns.rejected.connect(self.reject)
        layout.addWidget(btns)

        if goal:
            self.name.setText(goal.name)
            self.type.setCurrentText(goal.type)
            if goal.deadline:
                self.deadline.setText(goal.deadline.isoformat())
            self.daily_hours.setValue(goal.daily_hours)
            self.description.setPlainText(goal.description)
            self.syllabus_text.setPlainText(goal.syllabus_text)

    def _on_accept(self) -> None:
        if not self.name.text().strip():
            QMessageBox.warning(self, "Validation", "Name is required")
            return
        try:
            deadline = None
            if self.deadline.text().strip():
                deadline = date.fromisoformat(self.deadline.text().strip())
        except ValueError:
            QMessageBox.warning(self, "Validation", "Deadline must be YYYY-MM-DD")
            return
        self.accept()

    def get_data(self) -> dict:
        deadline = None
        if self.deadline.text().strip():
            deadline = date.fromisoformat(self.deadline.text().strip())
        return {
            "name": self.name.text().strip(),
            "goal_type": self.type.currentText(),
            "deadline": deadline,
            "daily_hours": self.daily_hours.value(),
            "description": self.description.toPlainText().strip(),
            "syllabus_text": self.syllabus_text.toPlainText().strip(),
        }


class SubjectDialog(QDialog):
    def __init__(self, parent, subject=None):
        super().__init__(parent)
        self.setWindowTitle("Subject" if subject is None else "Edit Subject")
        self._subject = subject

        layout = QVBoxLayout(self)
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignRight)

        self.name = QLineEdit()
        self.name.setPlaceholderText("e.g., Thermodynamics")
        form.addRow("Name *", self.name)

        self.weight = QDoubleSpinBox()
        self.weight.setRange(0.1, 10.0)
        self.weight.setDecimals(1)
        self.weight.setSingleStep(0.1)
        self.weight.setValue(1.0)
        form.addRow("Weight", self.weight)

        self.color = QLineEdit()
        self.color.setPlaceholderText("#RRGGBB (optional)")
        form.addRow("Color", self.color)

        layout.addLayout(form)

        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        layout.addWidget(btns)

        if subject:
            self.name.setText(subject.name)
            self.weight.setValue(subject.weight)
            if subject.color:
                self.color.setText(subject.color)

    def get_data(self) -> dict:
        return {
            "name": self.name.text().strip(),
            "weight": self.weight.value(),
            "color": self.color.text().strip() or None,
        }


class TopicDialog(QDialog):
    def __init__(self, parent, topic=None, subjects=None):
        super().__init__(parent)
        self.setWindowTitle("Topic" if topic is None else "Edit Topic")
        self._topic = topic

        layout = QVBoxLayout(self)
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignRight)

        self.name = QLineEdit()
        self.name.setPlaceholderText("e.g., Carnot Cycle")
        form.addRow("Name *", self.name)

        self.subject = QComboBox()
        for s in subjects or []:
            self.subject.addItem(s.name, s.id)
        form.addRow("Subject *", self.subject)

        self.parent = QComboBox()
        self.parent.addItem("None (top-level)", 0)
        form.addRow("Parent topic", self.parent)

        self.difficulty = QSpinBox()
        self.difficulty.setRange(1, 5)
        self.difficulty.setValue(3)
        form.addRow("Difficulty (1-5)", self.difficulty)

        self.importance = QSpinBox()
        self.importance.setRange(1, 5)
        self.importance.setValue(3)
        form.addRow("Importance (1-5)", self.importance)

        self.est_hours = QDoubleSpinBox()
        self.est_hours.setRange(0, 1000)
        self.est_hours.setDecimals(1)
        self.est_hours.setSingleStep(0.5)
        self.est_hours.setValue(1.0)
        form.addRow("Est. hours", self.est_hours)

        self.confidence = QSpinBox()
        self.confidence.setRange(0, 100)
        self.confidence.setValue(0)
        form.addRow("Confidence (0-100)", self.confidence)

        self.status = QComboBox()
        self.status.addItems(Status.all())
        form.addRow("Status", self.status)

        layout.addLayout(form)

        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        layout.addWidget(btns)

        if topic:
            self.name.setText(topic.name)
            idx = self.subject.findData(topic.subject_id)
            if idx >= 0:
                self.subject.setCurrentIndex(idx)
            if topic.parent_id:
                idx = self.parent.findData(topic.parent_id)
                if idx >= 0:
                    self.parent.setCurrentIndex(idx)
            self.difficulty.setValue(topic.difficulty)
            self.importance.setValue(topic.importance)
            self.est_hours.setValue(topic.est_hours)
            self.confidence.setValue(topic.confidence)
            self.status.setCurrentText(topic.status)

    def get_data(self) -> dict:
        parent_id = self.parent.currentData()
        return {
            "name": self.name.text().strip(),
            "subject_id": self.subject.currentData(),
            "parent_id": parent_id if parent_id != 0 else None,
            "difficulty": self.difficulty.value(),
            "importance": self.importance.value(),
            "est_hours": self.est_hours.value(),
            "confidence": self.confidence.value(),
            "status": self.status.currentText(),
        }


class GoalsPage(Page):
    key = "goals"

    def __init__(self, ctx: AppContext):
        super().__init__("My Syllabi / Goals", "One workspace per preparation goal.")
        self.ctx = ctx

        # Splitter: goal list on left, syllabus tree on right
        splitter = QSplitter(Qt.Horizontal)
        self.body.addWidget(splitter, 1)

        # Left: Goal list
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)

        # Toolbar
        toolbar = QHBoxLayout()
        self.btn_new_goal = QPushButton("New Goal")
        self.btn_new_goal.setObjectName("primary")
        self.btn_new_goal.clicked.connect(self._new_goal)
        self.btn_edit_goal = QPushButton("Edit")
        self.btn_edit_goal.clicked.connect(self._edit_goal)
        self.btn_archive_goal = QPushButton("Archive")
        self.btn_archive_goal.clicked.connect(self._archive_goal)
        self.btn_delete_goal = QPushButton("Delete")
        self.btn_delete_goal.clicked.connect(self._delete_goal)
        self.chk_show_archived = QCheckBox("Show archived")
        self.chk_show_archived.toggled.connect(self._refresh_goals)
        toolbar.addWidget(self.btn_new_goal)
        toolbar.addWidget(self.btn_edit_goal)
        toolbar.addWidget(self.btn_archive_goal)
        toolbar.addWidget(self.btn_delete_goal)
        toolbar.addStretch(1)
        toolbar.addWidget(self.chk_show_archived)
        left_layout.addLayout(toolbar)

        self.goal_list = QTreeWidget()
        self.goal_list.setHeaderLabels(["Goal", "Type", "Status", "Deadline", "Daily hrs"])
        self.goal_list.setSelectionMode(QAbstractItemView.SingleSelection)
        self.goal_list.itemSelectionChanged.connect(self._on_goal_selected)
        self.goal_list.itemDoubleClicked.connect(self._edit_goal)
        left_layout.addWidget(self.goal_list, 1)

        splitter.addWidget(left)

        # Right: Syllabus tree
        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)

        # Toolbar
        tree_toolbar = QHBoxLayout()
        self.btn_add_subject = QPushButton("Add Subject")
        self.btn_add_subject.setObjectName("primary")
        self.btn_add_subject.clicked.connect(self._add_subject)
        self.btn_add_topic = QPushButton("Add Topic")
        self.btn_add_topic.clicked.connect(self._add_topic)
        self.btn_edit_topic = QPushButton("Edit")
        self.btn_edit_topic.clicked.connect(self._edit_topic)
        self.btn_delete_topic = QPushButton("Delete")
        self.btn_delete_topic.clicked.connect(self._delete_topic)
        tree_toolbar.addWidget(self.btn_add_subject)
        tree_toolbar.addWidget(self.btn_add_topic)
        tree_toolbar.addWidget(self.btn_edit_topic)
        tree_toolbar.addWidget(self.btn_delete_topic)
        tree_toolbar.addStretch(1)
        right_layout.addLayout(tree_toolbar)

        self.topic_tree = QTreeWidget()
        self.topic_tree.setHeaderLabels(["Topic / Subject", "Diff", "Imp", "Est. hrs", "Status", "Progress"])
        self.topic_tree.setSelectionMode(QAbstractItemView.SingleSelection)
        self.topic_tree.setColumnWidth(0, 280)
        self.topic_tree.setColumnWidth(1, 50)
        self.topic_tree.setColumnWidth(2, 50)
        self.topic_tree.setColumnWidth(3, 70)
        self.topic_tree.setColumnWidth(4, 100)
        right_layout.addWidget(self.topic_tree, 1)

        splitter.addWidget(right)
        splitter.setSizes([350, 600])

        # Store subject list for topic dialog
        self._subjects_cache = []

    def on_show(self) -> None:
        self._refresh_goals()

    def on_goal_changed(self) -> None:
        self._refresh_goals()

    def _refresh_goals(self) -> None:
        self.goal_list.blockSignals(True)
        self.goal_list.clear()
        include_archived = self.chk_show_archived.isChecked()
        goals = self.ctx.goals.list(include_archived=include_archived)
        current_id = self.ctx.current_goal_id
        selected_item = None
        for g in goals:
            item = QTreeWidgetItem([
                g.name, g.type, g.status,
                g.deadline.isoformat() if g.deadline else "",
                f"{g.daily_hours:.1f}"
            ])
            item.setData(0, Qt.UserRole, g.id)
            if g.status == "archived":
                for i in range(5):
                    item.setForeground(i, Qt.gray)
            self.goal_list.addTopLevelItem(item)
            if g.id == current_id:
                selected_item = item
        if selected_item:
            self.goal_list.setCurrentItem(selected_item)
        self.goal_list.blockSignals(False)

    def _on_goal_selected(self) -> None:
        items = self.goal_list.selectedItems()
        if items:
            goal_id = items[0].data(0, Qt.UserRole)
            self.ctx.set_current_goal(goal_id)
            self._refresh_topics()

    def _refresh_topics(self) -> None:
        goal_id = self.ctx.current_goal_id
        self.topic_tree.clear()
        self._subjects_cache = []
        if goal_id is None:
            return
        subjects = self.ctx.syllabus.list_subjects(goal_id)
        self._subjects_cache = subjects
        for sub in subjects:
            sub_item = QTreeWidgetItem([sub.name, "", "", "", "", ""])
            sub_item.setData(0, Qt.UserRole, ("subject", sub.id))
            sub_item.setFlags(sub_item.flags() | Qt.ItemIsSelectable | Qt.ItemIsEnabled)
            font = sub_item.font(0)
            font.setBold(True)
            sub_item.setFont(0, font)
            self.topic_tree.addTopLevelItem(sub_item)
            self._add_topics_recursive(sub_item, goal_id, sub.id, None)
        self.topic_tree.expandAll()

    def _add_topics_recursive(self, parent_item: QTreeWidgetItem, goal_id: int, subject_id: int, parent_topic_id: Optional[int]) -> None:
        topics = self.ctx.syllabus.list_topics(goal_id, subject_id)
        for t in topics:
            if t.parent_id == parent_topic_id:
                item = QTreeWidgetItem([
                    t.name,
                    str(t.difficulty),
                    str(t.importance),
                    f"{t.est_hours:.1f}",
                    t.status,
                    "",  # progress - could add completion %
                ])
                item.setData(0, Qt.UserRole, ("topic", t.id))
                parent_item.addChild(item)
                self._add_topics_recursive(item, goal_id, subject_id, t.id)

    def _new_goal(self) -> None:
        dlg = GoalDialog(self, ctx=self.ctx)
        if dlg.exec() == QDialog.Accepted:
            data = dlg.get_data()
            try:
                goal = self.ctx.goals.create(**data)
                self._refresh_goals()
                # Select the new goal
                for i in range(self.goal_list.topLevelItemCount()):
                    item = self.goal_list.topLevelItem(i)
                    if item.data(0, Qt.UserRole) == goal.id:
                        self.goal_list.setCurrentItem(item)
                        break
                self.ctx.notify()
            except GoalValidationError as e:
                QMessageBox.warning(self, "Error", str(e))

    def _edit_goal(self) -> None:
        items = self.goal_list.selectedItems()
        if not items:
            return
        goal_id = items[0].data(0, Qt.UserRole)
        goal = self.ctx.goals.get(goal_id)
        if not goal:
            return
        dlg = GoalDialog(self, goal=goal, ctx=self.ctx)
        if dlg.exec() == QDialog.Accepted:
            data = dlg.get_data()
            try:
                self.ctx.goals.update(goal_id, **data)
                self._refresh_goals()
                self.ctx.notify()
            except GoalValidationError as e:
                QMessageBox.warning(self, "Error", str(e))

    def _archive_goal(self) -> None:
        items = self.goal_list.selectedItems()
        if not items:
            return
        goal_id = items[0].data(0, Qt.UserRole)
        goal = self.ctx.goals.get(goal_id)
        if not goal:
            return
        if goal.status == "archived":
            self.ctx.goals.restore(goal_id)
        else:
            self.ctx.goals.archive(goal_id)
        self._refresh_goals()
        self.ctx.notify()

    def _delete_goal(self) -> None:
        items = self.goal_list.selectedItems()
        if not items:
            return
        goal_id = items[0].data(0, Qt.UserRole)
        goal = self.ctx.goals.get(goal_id)
        if not goal:
            return
        reply = QMessageBox.question(
            self, "Delete Goal",
            f"Delete goal '{goal.name}' and ALL its data (subjects, topics, activities)?\nThis cannot be undone.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            try:
                self.ctx.goals.delete(goal_id)
                self._refresh_goals()
                self.ctx.notify()
            except GoalValidationError as e:
                QMessageBox.warning(self, "Error", str(e))

    def _add_subject(self) -> None:
        if self.ctx.current_goal_id is None:
            QMessageBox.information(self, "No goal", "Select or create a goal first.")
            return
        dlg = SubjectDialog(self)
        if dlg.exec() == QDialog.Accepted:
            data = dlg.get_data()
            try:
                self.ctx.syllabus.create_subject(self.ctx.current_goal_id, **data)
                self._refresh_topics()
                self.ctx.notify()
            except SyllabusValidationError as e:
                QMessageBox.warning(self, "Error", str(e))

    def _add_topic(self) -> None:
        if self.ctx.current_goal_id is None:
            QMessageBox.information(self, "No goal", "Select or create a goal first.")
            return
        dlg = TopicDialog(self, subjects=self._subjects_cache)
        if dlg.exec() == QDialog.Accepted:
            data = dlg.get_data()
            try:
                self.ctx.syllabus.create_topic(self.ctx.current_goal_id, **data)
                self._refresh_topics()
                self.ctx.notify()
            except SyllabusValidationError as e:
                QMessageBox.warning(self, "Error", str(e))

    def _edit_topic(self) -> None:
        items = self.topic_tree.selectedItems()
        if not items:
            return
        item = items[0]
        data = item.data(0, Qt.UserRole)
        if not data or data[0] != "topic":
            QMessageBox.information(self, "Select topic", "Select a topic to edit.")
            return
        topic_id = data[1]
        topic = self.ctx.syllabus.get_topic(topic_id)
        if not topic:
            return
        dlg = TopicDialog(self, topic=topic, subjects=self._subjects_cache)
        if dlg.exec() == QDialog.Accepted:
            data = dlg.get_data()
            try:
                self.ctx.syllabus.update_topic(topic_id, **data)
                self._refresh_topics()
                self.ctx.notify()
            except SyllabusValidationError as e:
                QMessageBox.warning(self, "Error", str(e))

    def _delete_topic(self) -> None:
        items = self.topic_tree.selectedItems()
        if not items:
            return
        item = items[0]
        data = item.data(0, Qt.UserRole)
        if not data or data[0] != "topic":
            QMessageBox.information(self, "Select topic", "Select a topic to delete.")
            return
        topic_id = data[1]
        topic = self.ctx.syllabus.get_topic(topic_id)
        if not topic:
            return
        reply = QMessageBox.question(
            self, "Delete Topic",
            f"Delete topic '{topic.name}' and all its subtopics?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            try:
                self.ctx.syllabus.delete_topic(topic_id)
                self._refresh_topics()
                self.ctx.notify()
            except SyllabusValidationError as e:
                QMessageBox.warning(self, "Error", str(e))