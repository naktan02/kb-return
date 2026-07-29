from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.catalog import PolicyCatalog
from app.domain.types import EventType, PaymentEventIn
from app.infrastructure.models import DemoSession
from app.services.calculations import ingest_and_calculate


async def create_demo(
    session: AsyncSession,
    catalog: PolicyCatalog,
    request_id: str,
) -> tuple[DemoSession, UUID]:
    user_id = uuid4()
    now = datetime.now(UTC)
    if session.bind is not None and session.bind.dialect.name == "postgresql":
        await session.execute(
            text("SELECT set_config('app.current_user_id', :user_id, true)"),
            {"user_id": str(user_id)},
        )
    demo_session = DemoSession(
        user_id=user_id,
        display_name="정영우",
        persona={
            "age_band": "20대",
            "gender": "남성",
            "job": "직장인",
            "benefit_capture_rate": 68,
            "cohort_percentile": 17,
            "owned_cards": ["KB-MY-WISH", "KB-KPASS-CREDIT"],
            "synthetic": True,
        },
        expires_at=now + timedelta(hours=8),
    )
    session.add(demo_session)
    # PostgreSQL RLS uses a transaction-local tenant context. Refresh while
    # that context is still active; commit clears set_config(..., true).
    await session.flush()
    await session.refresh(demo_session)
    await session.commit()

    events = [
        PaymentEventIn(
            source_system="DEMO_CARD_NETWORK",
            source_event_id=f"DEMO-{user_id}-001",
            event_type=EventType.APPROVAL,
            user_id=user_id,
            approval_id=f"A-{user_id}-001",
            occurred_at=now - timedelta(minutes=18),
            posted_at=now - timedelta(minutes=16),
            merchant_name="스타벅스 강남R점",
            merchant_category="cafe",
            mcc="5814",
            amount_krw=20_000,
            actual_reward_krw=0,
            payment_method="OTHER_CARD",
            issuer_code="OTHER",
        ),
        PaymentEventIn(
            source_system="DEMO_CARD_NETWORK",
            source_event_id=f"DEMO-{user_id}-002",
            event_type=EventType.APPROVAL,
            user_id=user_id,
            approval_id=f"A-{user_id}-002",
            occurred_at=now - timedelta(days=1, hours=2),
            posted_at=now - timedelta(days=1),
            merchant_name="쿠팡",
            merchant_category="online_shopping",
            mcc="5964",
            amount_krw=83_900,
            actual_reward_krw=420,
            payment_method="OTHER_CARD",
            issuer_code="OTHER",
        ),
        PaymentEventIn(
            source_system="DEMO_CARD_NETWORK",
            source_event_id=f"DEMO-{user_id}-003",
            event_type=EventType.APPROVAL,
            user_id=user_id,
            approval_id=f"A-{user_id}-003",
            occurred_at=now - timedelta(days=2, hours=4),
            posted_at=now - timedelta(days=2),
            merchant_name="신논현역",
            merchant_category="transit",
            mcc="4111",
            amount_krw=52_000,
            actual_reward_krw=0,
            payment_method="OTHER_CARD",
            issuer_code="OTHER",
        ),
    ]

    first_replay_id: UUID | None = None
    for index, event in enumerate(events):
        _, run, _, _ = await ingest_and_calculate(
            session,
            event,
            idempotency_key=f"demo:{user_id}:{index}",
            catalog=catalog,
            request_id=request_id,
            previous_month_spend_krw=450_000,
        )
        if first_replay_id is None:
            first_replay_id = run.id
    assert first_replay_id is not None
    return demo_session, first_replay_id
