from PySide6.QtWidgets import QApplication

from studyplanner.app.context import AppContext
from studyplanner.db.session import Database
from studyplanner.services.settings_service import SettingsService
from studyplanner.ui.main_window import NAV, MainWindow
from studyplanner.ui.theme import ThemeManager


def make(qtbot, db: Database, paths):
    settings = SettingsService(db)
    theme = ThemeManager(QApplication.instance(), settings.theme)
    ctx = AppContext(db, settings, paths)
    w = MainWindow(ctx, theme, paths)
    qtbot.addWidget(w)
    return w, ctx


def test_nav_has_all_nine_sections_in_order(qtbot, db, paths):
    w, _ = make(qtbot, db, paths)
    assert [k for k, *_ in NAV] == list(w.buttons)
    assert [t for _, t, _ in NAV] == ["Dashboard", "My Activities", "AI Study Planner", "Calendar", "Focus Timer",
                                      "My Syllabi / Goals", "Analytics", "Study Assistant", "Settings"]


def test_clicking_each_nav_button_switches_page(qtbot, db, paths):
    w, _ = make(qtbot, db, paths)
    for key in w.buttons:
        w.buttons[key].click()
        assert w.current_key == key


def test_ctrl_shortcut_navigation(qtbot, db, paths):
    from PySide6.QtCore import Qt
    w, _ = make(qtbot, db, paths)
    w.show()
    w.activateWindow()
    qtbot.waitUntil(w.isActiveWindow)
    qtbot.keyClick(w, Qt.Key_4, Qt.ControlModifier)
    assert w.current_key == "calendar"


def test_last_page_restored_after_restart(qtbot, db, paths):
    w, ctx = make(qtbot, db, paths)
    w.navigate("analytics")
    w.close()
    w2, _ = make(qtbot, db, paths)
    assert w2.current_key == "analytics"


def test_theme_switch_changes_stylesheet_and_persists(qtbot, db, paths):
    w, ctx = make(qtbot, db, paths)
    before = QApplication.instance().styleSheet()
    page = w.pages["settings"]
    page.theme_box.setCurrentIndex(page.theme_box.findData("light"))
    assert QApplication.instance().styleSheet() != before
    assert "#fbfbfc" in QApplication.instance().styleSheet()
    assert ctx.settings.theme == "light"


def test_window_geometry_persisted(qtbot, db, paths):
    w, ctx = make(qtbot, db, paths)
    w.resize(1000, 700)
    w.close()
    assert ctx.settings.get("window_geometry") != ""


def test_dashboard_shows_real_date(qtbot, db, paths):
    from datetime import datetime
    w, _ = make(qtbot, db, paths)
    assert w.pages["dashboard"].day.text() == datetime.now().strftime("%A")