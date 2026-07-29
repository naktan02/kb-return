"""선택한 합성 고객 시나리오와 첫 혜택 내역을 원탭 세션으로 만든다.

실제 개인정보나 카드 원장을 복사하지 않는다. 각 세션은 독립된 사용자 UUID를
받아 여러 방문자의 조회 결과가 섞이지 않도록 한다.
"""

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
    """합성 고객 세션과 시간차가 있는 초기 결제 세 건을 만든다."""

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
    # PostgreSQL RLS의 사용자 문맥은 현재 트랜잭션에만 유효하다. commit하면
    # set_config(..., true)가 해제되므로 그 전에 flush와 refresh를 끝낸다.
    await session.flush()
    await session.refresh(demo_session)
    await session.commit()

    occurred_times = (
        now - timedelta(minutes=18),
        now - timedelta(days=1, hours=2),
        now - timedelta(days=2, hours=4),
    )
    # 첫 화면이 빈 목록으로 시작하지 않도록 최근·전일·이틀 전의 검수된 활동을
    # 만든다. 모두 실제 내부 수신과 같은 PaymentEventIn 경로를 통과한다.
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
