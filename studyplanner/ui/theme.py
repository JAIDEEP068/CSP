"""Dark/light theming via a single QSS template."""
from __future__ import annotations

from string import Template

from PySide6.QtWidgets import QApplication

PALETTES: dict[str, dict[str, str]] = {
    "dark": dict(bg="#0f1115", sidebar="#13151a", surface="#181b21", surface2="#1f232b", border="#262a33",
                 text="#e7e9ee", muted="#8a909c", accent="#7c83ff", accent_hover="#9197ff", accent_text="#0f1115",
                 hover="#1c1f27", checked="#222633", danger="#e06c75", success="#98c379", warning="#e5c07b"),
    "light": dict(bg="#fbfbfc", sidebar="#f3f4f6", surface="#ffffff", surface2="#f1f2f4", border="#e3e5e9",
                  text="#1c1f26", muted="#6b7280", accent="#5b5fe0", accent_hover="#4b4fd0", accent_text="#ffffff",
                  hover="#eceef1", checked="#e6e8f8", danger="#e06c75", success="#98c379", warning="#e5c07b"),
}

QSS = Template("""
* { font-family: "Segoe UI", "Inter", "Helvetica Neue", sans-serif; font-size: 13px; }
QMainWindow, QDialog, QMessageBox { background: $bg; }
QWidget#page, QStackedWidget { background: $bg; }
QLabel { color: $text; background: transparent; }
QLabel#h1 { font-size: 24px; font-weight: 600; }
QLabel#h2 { font-size: 15px; font-weight: 600; }
QLabel#muted { color: $muted; }
QLabel#hero { font-size: 30px; font-weight: 600; }
QLabel#brand { font-size: 15px; font-weight: 700; padding: 4px 10px; }
QLabel#version { color: $muted; font-size: 11px; padding: 4px 10px; }
QFrame#sidebar { background: $sidebar; border: none; border-right: 1px solid $border; }
QFrame#sep { background: $border; max-height: 1px; min-height: 1px; border: none; }
QFrame#card { background: $surface; border: 1px solid $border; border-radius: 10px; }
QFrame#card QLabel { background: transparent; }
QPushButton[nav="true"] { text-align: left; padding: 8px 12px; border: none; border-radius: 6px;
    color: $muted; background: transparent; }
QPushButton[nav="true"]:hover { background: $hover; color: $text; }
QPushButton[nav="true"]:checked { background: $checked; color: $text; font-weight: 600; }
QPushButton { padding: 7px 14px; border-radius: 6px; border: 1px solid $border; background: $surface2; color: $text; }
QPushButton:hover { background: $hover; }
QPushButton#primary { background: $accent; border: none; color: $accent_text; font-weight: 600; }
QPushButton#primary:hover { background: $accent_hover; }
QPushButton:pressed { background: $checked; }
QPushButton:disabled { color: $muted; background: $surface2; border-color: $border; }

QComboBox { padding: 6px 10px; border: 1px solid $border; border-radius: 6px; background: $surface2; color: $text; min-width: 140px; }
QComboBox:hover { border-color: $accent; }
QComboBox:focus { border-color: $accent; }
QComboBox QAbstractItemView { background: $surface; color: $text; border: 1px solid $border; selection-background-color: $checked; selection-color: $text; }
QComboBox::drop-down { border: none; width: 20px; }
QComboBox::down-arrow { image: none; border-left: 5px solid transparent; border-right: 5px solid transparent; border-top: 5px solid $text; margin-right: 8px; }

QLineEdit, QTextEdit, QSpinBox, QDoubleSpinBox, QDateTimeEdit {
    padding: 6px 10px; border: 1px solid $border; border-radius: 6px; background: $surface; color: $text; selection-background-color: $checked;
}
QLineEdit:hover, QTextEdit:hover, QSpinBox:hover, QDoubleSpinBox:hover { border-color: $accent; }
QLineEdit:focus, QTextEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus { border-color: $accent; }
QSpinBox::up-button, QSpinBox::down-button, QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {
    width: 20px; border: none; background: transparent; }
QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover { background: $hover; }
QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover { background: $hover; }

QTableWidget { background: $surface; alternate-background-color: $surface2; border: 1px solid $border; gridline-color: $border; selection-background-color: $checked; selection-color: $text; }
QTableWidget::item { padding: 6px 8px; border: none; }
QTableWidget::item:selected { background: $checked; }
QHeaderView::section { background: $surface2; color: $text; padding: 8px; border: 1px solid $border; font-weight: 600; }
QHeaderView::section:horizontal { border-bottom: 2px solid $border; }

QTreeWidget { background: $surface; border: 1px solid $border; selection-background-color: $checked; selection-color: $text; }
QTreeWidget::item { padding: 6px 8px; border: none; }
QTreeWidget::item:selected { background: $checked; }
QTreeWidget::item:hover { background: $hover; }
QTreeWidget::branch { background: transparent; }
QTreeWidget::branch:has-children:!has-siblings:closed,
QTreeWidget::branch:has-children:has-siblings:closed { border-image: none; image: none; }
QTreeWidget::branch:has-children:!has-siblings:open,
QTreeWidget::branch:has-children:has-siblings:open { border-image: none; image: none; }

QListWidget { background: $surface; border: 1px solid $border; selection-background-color: $checked; selection-color: $text; }
QListWidget::item { padding: 8px 10px; border: none; border-radius: 6px; }
QListWidget::item:selected { background: $checked; color: $text; }
QListWidget::item:hover { background: $hover; }
QListWidget::item:selected:hover { background: $checked; }

QProgressBar { border: 1px solid $border; border-radius: 6px; background: $surface2; text-align: center; color: $text; height: 20px; }
QProgressBar::chunk { background: $accent; border-radius: 5px; }
QProgressBar[format*="Overall"]::chunk { background: $accent; }
QProgressBar[format*="100%"]::chunk { background: $success; }

QMenu { background: $surface; border: 1px solid $border; padding: 4px; }
QMenu::item { padding: 8px 24px 8px 16px; border-radius: 4px; }
QMenu::item:selected { background: $checked; }
QMenu::separator { height: 1px; background: $border; margin: 4px 8px; }

QToolTip { background: $surface; color: $text; border: 1px solid $border; padding: 4px; }

QScrollArea { border: none; background: transparent; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 0; }
QScrollBar::handle:vertical { background: $border; border-radius: 5px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: $muted; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; width: 0; }

/* Kanban column styling */
QWidget[kanban="true"] { background: $surface2; border: 1px solid $border; border-radius: 10px; }
QWidget[kanban="true"] QListWidget { border: none; background: transparent; }
QWidget[kanban="true"] QListWidget::item {
    background: $surface; border: 1px solid $border; border-radius: 8px; margin: 4px; padding: 10px;
}
QWidget[kanban="true"] QListWidget::item:selected { background: $checked; border-color: $accent; }
QWidget[kanban="true"] QListWidget::item:hover { background: $hover; }

QCheckBox { spacing: 8px; }
QCheckBox::indicator { width: 16px; height: 16px; border: 1px solid $border; border-radius: 4px; background: $surface; }
QCheckBox::indicator:checked { background: $accent; border-color: $accent; image: url(data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMTIiIGhlaWdodD0iOSIgdmlld0JveD0iMCAwIDEyIDkiIGZpbGw9Im5vbmUiIHhtbG5zPSJodHRwOi8vd3d3LnczLm9yZy8yMDAwL3N2ZyI+CjxwYXRoIGQ9Ik0xIDQuNUw0LjUgOEwxMSAxIiBzdHJva2U9IiMwZjExMTUiIHN0cm9rZS13aWR0aD0iMiIgc3Ryb2tlLWxpbmVjYXA9InJvdW5kIiBzdHJva2UtbGluZWpvaW49InJvdW5kIi8+Cjwvc3ZnPg==); }
QCheckBox::indicator:hover { border-color: $accent; }

QGroupBox { border: 1px solid $border; border-radius: 8px; margin-top: 12px; padding-top: 8px; }
QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 6px; color: $muted; }
""")


class ThemeManager:
    def __init__(self, app: QApplication, initial: str = "dark"):
        self._app = app
        self.name = initial
        self.apply(initial)

    def apply(self, name: str) -> None:
        if name not in PALETTES:
            raise ValueError(f"Unknown theme: {name}")
        self.name = name
        self._app.setStyleSheet(QSS.substitute(PALETTES[name]))