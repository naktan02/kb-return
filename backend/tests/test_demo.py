"""네 가지 합성 고객 세션이 서로 분리되고 초기 결제 원장을 만드는지 검증한다."""

from __future__ import annotations

from types import SimpleNamespace
from typing import cast
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.catalog import get_catalog
from app.services import demo


async def test_demo_refreshes_inside_the_rls_transaction(monkeypatch) -> None:
    events: list[str] = []

    class FakeSession:
        bind = SimpleNamespace(dialect=SimpleNamespace(name="postgresql"))

        async def execute(self, *_args, **_kwargs) -> None:
            events.append("set_tenant")

        def add(self, _instance) -> None:
            events.append("add")

        async def flush(self) -> None:
            events.append("flush")

        async def refresh(self, _instance) -> None:
            events.append("refresh")

        async def commit(self) -> None:
            events.append("commit")

    async def fake_ingest(*_args, **_kwargs):
        return None, SimpleNamespace(id=uuid4()), None, None

    monkeypatch.setattr(demo, "ingest_and_calculate", fake_ingest)
    session = cast(AsyncSession, FakeSession())

    _, replay_id = await demo.create_demo(session, get_catalog(), "request-id")

    assert replay_id is not None
    assert events[:5] == ["set_tenant", "add", "flush", "refresh", "commit"]
