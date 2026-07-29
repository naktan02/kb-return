from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.catalog import PolicyCatalog
from app.domain.types import PaymentEventIn
from app.infrastructure.models import DemoSession
from app.services.calculations import ingest_and_calculate
from app.services.synthetic_activity import build_synthetic_event, get_scenario


async def create_demo(
    session: AsyncSession,
    catalog: PolicyCatalog,
    request_id: str,
    scenario_code: str | None = None,
) -> tuple[DemoSession, UUID]:
    user_id = uuid4()
    now = datetime.now(UTC)
    scenario = get_scenario(scenario_code)
    if session.bind is not None and session.bind.dialect.name == "postgresql":
        await session.execute(
            text("SELECT set_config('app.current_user_id', :user_id, true)"),
            {"user_id": str(user_id)},
        )
    demo_session = DemoSession(
        id=uuid4(),
        user_id=user_id,
        display_name=scenario.display_name,
        persona=scenario.persona(),
        expires_at=now + timedelta(hours=8),
    )
    session.add(demo_session)
    # PostgreSQL RLS uses a transaction-local tenant context. Refresh while
    # that context is still active; commit clears set_config(..., true).
    await session.flush()
    await session.refresh(demo_session)
    await session.commit()

    occurred_times = (
        now - timedelta(minutes=18),
        now - timedelta(days=1, hours=2),
        now - timedelta(days=2, hours=4),
    )
    events: list[PaymentEventIn] = [
        build_synthetic_event(
            scenario,
            session_id=demo_session.id,
            user_id=user_id,
            sequence=index,
            occurred_at=occurred_at,
        )
        for index, occurred_at in enumerate(occurred_times)
    ]

    first_replay_id: UUID | None = None
    for index, event in enumerate(events):
        _, run, _, _ = await ingest_and_calculate(
            session,
            event,
            idempotency_key=f"synthetic:{demo_session.id}:{index}",
            catalog=catalog,
            request_id=request_id,
            previous_month_spend_krw=scenario.previous_month_spend_krw,
        )
        if first_replay_id is None:
            first_replay_id = run.id
    assert first_replay_id is not None
    return demo_session, first_replay_id
