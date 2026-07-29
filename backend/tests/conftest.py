from __future__ import annotations

import atexit
import os
import shutil
import tempfile
from pathlib import Path

_TEST_DATABASE_DIRECTORY = Path(tempfile.mkdtemp(prefix="kbreturn-pytest-"))
_TEST_DATABASE_PATH = _TEST_DATABASE_DIRECTORY / "kbreturn-test.db"
atexit.register(shutil.rmtree, _TEST_DATABASE_DIRECTORY, True)

# Every test process receives a fresh ledger. This prevents create_all from
# silently reusing an older SQLite schema while still exercising real commits.
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{_TEST_DATABASE_PATH.as_posix()}"
os.environ.setdefault("APP_SECRET", "test-secret-that-is-long-enough-for-jwt")
os.environ.setdefault("EVENT_HMAC_SECRET", "test-hmac-secret")
os.environ.setdefault("ALLOWED_HOSTS", "testserver,localhost,127.0.0.1")
os.environ.setdefault("DEMO_MODE", "true")
