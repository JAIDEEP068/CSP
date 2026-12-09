from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QVBoxLayout, QWidget

from studyplanner.ui.widgets.common import EmptyState, label


class Page(QWidget):
    """Base page: title header + body layout."""
    key = ""

    def __init__(self, title: str, subtitle: str = ""):
        super().__init__()
        self.setObjectName("page")
        self.setAttribute(Qt.WA_StyledBackground, True)
        root = QVBoxLayout(self)
        root.setContentsMargins(36, 30, 36, 30)
        root.setSpacing(6)
        root.addWidget(label(title, "h1"))
        if subtitle:
            root.addWidget(label(subtitle, "muted", wrap=True))
        root.addSpacing(14)
        self.body = QVBoxLayout()
        self.body.setSpacing(14)
        root.addLayout(self.body)
        root.addStretch(1)

    def on_show(self) -> None:  # hook for pages that need to refresh
        pass


class StagePage(Page):
    """Honest placeholder for a feature scheduled in a later stage."""

    def __init__(self, key: str, title: str, subtitle: str, stage: int, blurb: str):
        super().__init__(title, subtitle)
        self.key = key
        self.body.addWidget(EmptyState(f"Arrives in Stage {stage}", blurb))
