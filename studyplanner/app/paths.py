"""Filesystem locations. STUDYPLANNER_HOME overrides everything (used by tests)."""
from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path

from studyplanner import APP_NAME


@dataclass(frozen=True)
class AppPaths:
    root: Path

    @property
    def db_file(self) -> Path:
        return self.root / "studyplanner.db"

    @property
    def log_dir(self) -> Path:
        return self.root / "logs"

    @property
    def backup_dir(self) -> Path:
        return self.root / "backups"

    def ensure(self) -> "AppPaths":
        for p in (self.root, self.log_dir, self.backup_dir):
            p.mkdir(parents=True, exist_ok=True)
        return self


def default_root() -> Path:
    override = os.environ.get("STUDYPLANNER_HOME")
    if override:
        return Path(override)
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
        return Path(base) / APP_NAME
    return Path.home() / f".{APP_NAME.lower()}"


def get_paths() -> AppPaths:
    return AppPaths(default_root()).ensure()
