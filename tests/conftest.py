import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from studyplanner.app.paths import AppPaths
from studyplanner.db.migrate import upgrade_to_head
from studyplanner.db.session import Database


@pytest.fixture
def paths(tmp_path):
    return AppPaths(tmp_path / "home").ensure()


@pytest.fixture
def db(paths):
    upgrade_to_head(paths.db_file, paths.backup_dir)
    d = Database(paths.db_file)
    yield d
    d.dispose()
