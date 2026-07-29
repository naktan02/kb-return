"""각 테스트에 격리된 SQLite 스키마·세션·인증 헤더를 제공하는 공통 준비 코드."""

from __future__ import annotations

import atexit
import os
import shutil
import tempfile
from pathlib import Path

_TEST_DATABASE_DIRECTORY = Path(tempfile.mkdtemp(prefix="kbreturn-pytest-"))
_TEST_DATABASE_PATH = _TEST_DATABASE_DIRECTORY / "kbreturn-test.db"
atexit.register(shutil.rmtree, _TEST_DATABASE_DIRECTORY, True)

# 테스트 프로세스마다 새 원장 DB를 사용한다. 실제 commit 흐름은 검증하면서도
# create_all이 이전 SQLite 스키마를 조용히 재사용하는 일을 막는다.
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{_TEST_DATABASE_PATH.as_posix()}"
os.environ.setdefault("APP_SECRET", "test-secret-that-is-long-enough-for-jwt")
os.environ.setdefault("EVENT_HMAC_SECRET", "test-hmac-secret")
os.environ.setdefault("ALLOWED_HOSTS", "testserver,localhost,127.0.0.1")
os.environ.setdefault("DEMO_MODE", "true")
