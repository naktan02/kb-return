"""선택한 합성 고객 시나리오와 첫 혜택 내역을 원탭 세션으로 만든다.

실제 개인정보나 카드 원장을 복사하지 않는다. 각 세션은 독립된 사용자 UUID를
받아 여러 방문자의 조회 결과가 섞이지 않도록 한다.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.catalog import PolicyCatalog
from app.domain.types import PaymentEventIn
from app.infrastructure.models import DemoSession
from app.services.calculations import ingest_and_calculate
from app.services.synthetic_activity import build_synthetic_event, get_scenario


KOREA_TIMEZONE = ZoneInfo("Asia/Seoul")


def _month_occurrence(now: datetime, months_ago: int, index: int) -> datetime:
    """데모 실적 결제를 넣을 과거 달의 한국 시간 기준 시각을 만든다."""

    local_now = now.astimezone(KOREA_TIMEZONE)
    year = local_now.year
    month = local_now.month - months_ago
    while month <= 0:
        year -= 1
        month += 12
    return local_now.replace(
        year=year,
        month=month,
        day=2 + index,
        hour=9 + (index * 3) % 12,
        minute=(index * 7) % 60,
        second=0,
        microsecond=0,
    ).astimezone(UTC)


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

    history = [
        (months_ago, index)
        for months_ago in range(3, -1, -1)
        for index in range(24)
    ]
    events: list[PaymentEventIn] = [
        build_synthetic_event(
            scenario,
            session_id=demo_session.id,
            user_id=user_id,
            sequence=months_ago * 24 + index,
            occurred_at=(
                now - timedelta(minutes=18)
                if months_ago == 0 and index == 10
                else _month_occurrence(now, months_ago, index)
            ),
            # 기존 사용처·금액 흐름은 유지하고, 보유 KB 카드의 월 실적도 실제 이력으로 쌓는다.
            instrument_index=(
                3
                if index % 12 in (1, 2, 4, 5, 8)
                else 1
                if index % 12 in (0, 3, 6, 7, 9)
                else 0
                if index % 12 == 10
                else 2
            ),
        )
        for months_ago, index in history
    ]

    first_replay_id: UUID | None = None
    latest_occurred_at = max(event.occurred_at for event in events)
    for index, event in sorted(enumerate(events), key=lambda item: item[1].occurred_at):
        _, run, _, _ = await ingest_and_calculate(
            session,
            event,
            idempotency_key=f"synthetic:{demo_session.id}:{index}",
            catalog=catalog,
            request_id=request_id,
            previous_month_spend_krw=scenario.previous_month_spend_krw,
        )
        if event.occurred_at == latest_occurred_at:
            first_replay_id = run.id
    assert first_replay_id is not None
    return demo_session, first_replay_id
