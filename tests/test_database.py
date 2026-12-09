import sqlite3
from datetime import date

import pytest
from alembic.autogenerate import compare_metadata
from alembic.runtime.migration import MigrationContext
from sqlalchemy import create_engine, select
from sqlalchemy.exc import IntegrityError

from studyplanner.db.base import Base
from studyplanner.db.migrate import current_revision, head_revision, upgrade_to_head
from studyplanner.db.models import Activity, Goal, Subject, Topic
from studyplanner.db.session import Database, sqlite_url

EXPECTED_TABLES = {
    "goals", "subjects", "topics", "recurrence_rules", "plans", "plan_revisions", "activities", "events",
    "focus_sessions", "mock_tests", "notes", "notification_log", "settings", "ai_runs", "google_sync_state",
}


def test_fresh_db_migrates_to_head(paths):
    assert not paths.db_file.exists()
    upgrade_to_head(paths.db_file, paths.backup_dir)
    assert current_revision(paths.db_file) == head_revision()
    tables = {r[0] for r in sqlite3.connect(paths.db_file).execute("select name from sqlite_master where type='table'")}
    assert EXPECTED_TABLES <= tables


def test_migration_is_idempotent_and_does_not_backup_when_current(paths):
    upgrade_to_head(paths.db_file, paths.backup_dir)
    upgrade_to_head(paths.db_file, paths.backup_dir)
    assert list(paths.backup_dir.iterdir()) == []


def test_outdated_db_is_backed_up_before_upgrade(paths, monkeypatch):
    upgrade_to_head(paths.db_file, paths.backup_dir)
    con = sqlite3.connect(paths.db_file)
    con.execute("update alembic_version set version_num='0000'")  # simulate an older schema
    con.commit(); con.close()
    monkeypatch.setattr("studyplanner.db.migrate.command.upgrade", lambda *a, **k: None)
    upgrade_to_head(paths.db_file, paths.backup_dir)
    assert len(list(paths.backup_dir.glob("*.db"))) == 1


def test_models_match_migrations(paths):
    upgrade_to_head(paths.db_file, paths.backup_dir)
    engine = create_engine(sqlite_url(paths.db_file))
    with engine.connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn, opts={"compare_type": True}), Base.metadata)
    engine.dispose()
    assert diff == []


def test_foreign_keys_enforced_and_goal_delete_cascades(db):
    with db.session_scope() as s:
        g = Goal(name="GATE ME 2027", type="exam", deadline=date(2027, 2, 1))
        s.add(g); s.flush()
        sub = Subject(goal_id=g.id, name="Thermodynamics"); s.add(sub); s.flush()
        t = Topic(goal_id=g.id, subject_id=sub.id, name="Cycles"); s.add(t); s.flush()
        s.add(Activity(goal_id=g.id, topic_id=t.id, title="Read ch.3"))
        gid = g.id
    with db.session_scope() as s:
        s.delete(s.get(Goal, gid))
    with db.session_scope() as s:
        assert s.scalar(select(Topic.id)) is None
        assert s.scalar(select(Activity.id)) is None
        assert s.scalar(select(Subject.id)) is None


def test_orphan_row_rejected(db):
    with pytest.raises(IntegrityError):
        with db.session_scope() as s:
            s.add(Activity(goal_id=9999, title="orphan"))


def test_data_persists_across_connections(paths, db):
    with db.session_scope() as s:
        s.add(Goal(name="Persist me"))
    db.dispose()
    db2 = Database(paths.db_file)
    with db2.session_scope() as s:
        assert s.scalar(select(Goal.name)) == "Persist me"
    db2.dispose()
