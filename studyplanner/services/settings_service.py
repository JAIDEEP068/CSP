from __future__ import annotations

from studyplanner.db.models import Setting
from studyplanner.db.session import Database

DEFAULTS: dict[str, str] = {
    "theme": "dark",
    "last_page": "dashboard",
    "window_geometry": "",
}
THEMES = ("dark", "light")


class SettingsService:
    """Key/value settings persisted in SQLite. Secrets never go here."""

    def __init__(self, db: Database):
        self._db = db

    def get(self, key: str) -> str:
        with self._db.session_scope() as s:
            row = s.get(Setting, key)
            if row is not None:
                return row.value
        return DEFAULTS.get(key, "")

    def set(self, key: str, value: str) -> None:
        with self._db.session_scope() as s:
            row = s.get(Setting, key)
            if row is None:
                s.add(Setting(key=key, value=value))
            else:
                row.value = value

    @property
    def theme(self) -> str:
        t = self.get("theme")
        return t if t in THEMES else "dark"

    @theme.setter
    def theme(self, value: str) -> None:
        if value not in THEMES:
            raise ValueError(f"Unknown theme: {value}")
        self.set("theme", value)
