from __future__ import annotations

import os

os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./kbreturn-test.db")
os.environ.setdefault("APP_SECRET", "test-secret-that-is-long-enough-for-jwt")
os.environ.setdefault("EVENT_HMAC_SECRET", "test-hmac-secret")
os.environ.setdefault("ALLOWED_HOSTS", "testserver,localhost,127.0.0.1")
os.environ.setdefault("DEMO_MODE", "true")
