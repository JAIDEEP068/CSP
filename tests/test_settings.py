import pytest

from studyplanner.db.session import Database
from studyplanner.services.settings_service import SettingsService


def test_defaults(db):
    s = SettingsService(db)
    assert s.theme == "dark" and s.get("last_page") == "dashboard"


def test_set_get_and_overwrite(db):
    s = SettingsService(db)
    s.set("last_page", "calendar"); s.set("last_page", "focus")
    assert s.get("last_page") == "focus"


def test_theme_persists_across_restart(paths, db):
    SettingsService(db).theme = "light"
    db.dispose()
    db2 = Database(paths.db_file)
    assert SettingsService(db2).theme == "light"
    db2.dispose()


def test_invalid_theme_rejected(db):
    with pytest.raises(ValueError):
        SettingsService(db).theme = "neon"


def test_corrupt_theme_value_falls_back(db):
    s = SettingsService(db)
    s.set("theme", "garbage")
    assert s.theme == "dark"
