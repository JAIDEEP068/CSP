"""Programmatic Alembic runner with an automatic pre-migration backup."""
from __future__ import annotations

import logging
import shutil
from datetime import datetime
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine

from .session import sqlite_url

log = logging.getLogger(__name__)
MIGRATIONS_DIR = Path(__file__).parent / "migrations"


def _config(url: str) -> Config:
    cfg = Config()
    cfg.set_main_option("script_location", str(MIGRATIONS_DIR))
    cfg.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    return cfg


def head_revision() -> str:
    return ScriptDirectory.from_config(_config("sqlite://")).get_current_head()


def current_revision(db_path: Path) -> str | None:
    engine = create_engine(sqlite_url(db_path))
    try:
        with engine.connect() as conn:
            return MigrationContext.configure(conn).get_current_revision()
    finally:
        engine.dispose()


def upgrade_to_head(db_path: Path, backup_dir: Path | None = None) -> str:
    """Bring the database to the latest schema. Backs up an existing, outdated DB first."""
    db_path = Path(db_path)
    head = head_revision()
    if db_path.exists() and backup_dir is not None:
        cur = current_revision(db_path)
        if cur is not None and cur != head:
            backup_dir.mkdir(parents=True, exist_ok=True)
            dest = backup_dir / f"{db_path.stem}-{cur}-{datetime.now():%Y%m%d-%H%M%S}.db"
            shutil.copy2(db_path, dest)
            log.info("Backed up database to %s before migrating %s -> %s", dest, cur, head)
    command.upgrade(_config(sqlite_url(db_path)), "head")
    log.info("Database at revision %s", head)
    return head
