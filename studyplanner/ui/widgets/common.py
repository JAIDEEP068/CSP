from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout, QWidget


def label(text: str, name: str = "", wrap: bool = False) -> QLabel:
    lb = QLabel(text)
    if name:
        lb.setObjectName(name)
    lb.setWordWrap(wrap)
    return lb


class Card(QFrame):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("card")
        self.layout_ = QVBoxLayout(self)
        self.layout_.setContentsMargins(20, 18, 20, 18)
        self.layout_.setSpacing(8)


class EmptyState(Card):
    def __init__(self, title: str, text: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.layout_.setContentsMargins(32, 36, 32, 36)
        self.layout_.setAlignment(Qt.AlignCenter)
        t = label(title, "h2")
        t.setAlignment(Qt.AlignCenter)
        m = label(text, "muted", wrap=True)
        m.setAlignment(Qt.AlignCenter)
        self.layout_.addWidget(t)
        self.layout_.addWidget(m)
