from __future__ import annotations

import logging
import sys

from PySide6.QtWidgets import QApplication, QMessageBox

from studyplanner import APP_NAME, __version__
from studyplanner.app.context import AppContext
from studyplanner.app.logging_setup import install_excepthook, setup_logging
from studyplanner.app.paths import get_paths
from studyplanner.db.migrate import upgrade_to_head
from studyplanner.db.session import Database
from studyplanner.services.settings_service import SettingsService
from studyplanner.ui.main_window import MainWindow
from studyplanner.ui.theme import ThemeManager


def main(argv: list[str] | None = None) -> int:
    paths = get_paths()
    setup_logging(paths.log_dir)
    log = logging.getLogger("studyplanner")
    log.info("Starting %s v%s (data: %s)", APP_NAME, __version__, paths.root)

    app = QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName(APP_NAME)
    install_excepthook(lambda title, text: QMessageBox.critical(None, title, text))

    try:
        upgrade_to_head(paths.db_file, paths.backup_dir)
    except Exception:
        log.exception("Database migration failed")
        QMessageBox.critical(None, "Database error",
                             f"The database could not be upgraded.\nYour data was not modified beyond a backup in:\n"
                             f"{paths.backup_dir}\n\nSee the log in {paths.log_dir}.")
        return 1

    db = Database(paths.db_file)
    settings = SettingsService(db)
    theme = ThemeManager(app, settings.theme)
    ctx = AppContext(db, settings, paths)
    window = MainWindow(ctx, theme, paths)
    window.show()
    code = app.exec()
    db.dispose()
    return code