import os
import shutil
import tempfile
from pathlib import Path


_PYTEST_DB_DIR = Path(tempfile.mkdtemp(prefix="werewolf_pytest_db_"))
os.environ["DATABASE_URL"] = f"sqlite:///{_PYTEST_DB_DIR / 'werewolf_arena_test.db'}"


def pytest_sessionfinish(session, exitstatus):
    shutil.rmtree(_PYTEST_DB_DIR, ignore_errors=True)
