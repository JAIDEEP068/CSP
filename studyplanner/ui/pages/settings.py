from __future__ import annotations

from PySide6.QtCore import QUrl, Qt
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QPushButton

from studyplanner import __version__
from studyplanner.app.paths import AppPaths
from studyplanner.db.migrate import current_revision
from studyplanner.services.settings_service import SettingsService
from studyplanner.ui.pages.base import Page
from studyplanner.ui.theme import ThemeManager
from studyplanner.ui.widgets.common import Card, label


class SettingsPage(Page):
    key = "settings"

    def __init__(self, settings: SettingsService, theme: ThemeManager, paths: AppPaths):
        super().__init__("Settings", "Appearance, data locations and application info.")
        self._settings, self._theme, self._paths = settings, theme, paths

        # Appearance
        card = Card()
        card.layout_.addWidget(label("Appearance", "h2"))
        row = QHBoxLayout()
        row.addWidget(label("Theme"))
        self.theme_box = QComboBox()
        self.theme_box.addItem("Dark", "dark")
        self.theme_box.addItem("Light", "light")
        self.theme_box.setCurrentIndex(self.theme_box.findData(settings.theme))
        self.theme_box.currentIndexChanged.connect(self._on_theme)
        row.addWidget(self.theme_box)
        row.addStretch(1)
        card.layout_.addLayout(row)
        self.body.addWidget(card)

        # Data
        data = Card()
        data.layout_.addWidget(label("Data and logs", "h2"))
        data.layout_.addWidget(label("Everything is stored locally on this PC.", "muted"))
        for caption, path in (("Database", paths.db_file), ("Logs", paths.log_dir), ("Backups", paths.backup_dir)):
            lb = label(f"{caption}: {path}", "muted", wrap=True)
            lb.setTextInteractionFlags(Qt.TextSelectableByMouse)
            data.layout_.addWidget(lb)
        btns = QHBoxLayout()
        for text, target in (("Open data folder", paths.root), ("Open log folder", paths.log_dir)):
            b = QPushButton(text)
            b.clicked.connect(lambda _=False, t=target: QDesktopServices.openUrl(QUrl.fromLocalFile(str(t))))
            btns.addWidget(b)
        btns.addStretch(1)
        data.layout_.addLayout(btns)
        self.body.addWidget(data)

        # About
        about = Card()
        about.layout_.addWidget(label("About", "h2"))
        self.about_lbl = label("", "muted")
        about.layout_.addWidget(self.about_lbl)
        self.body.addWidget(about)
        self.on_show()

    def _on_theme(self) -> None:
        name = self.theme_box.currentData()
        self._theme.apply(name)
        self._settings.theme = name

    def on_show(self) -> None:
        rev = current_revision(self._paths.db_file) or "unknown"
        self.about_lbl.setText(f"StudyPlanner v{__version__}  ·  database schema revision {rev}")
