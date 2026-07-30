"""선택한 합성 고객과 최근 네 달의 월간 결제 일정을 세션으로 만든다.

실제 개인정보나 카드 원장을 복사하지 않는다. 각 세션은 독립된 사용자 UUID와
날짜별 고정 업무키를 받아 여러 방문자나 반복 요청의 결과가 섞이지 않는다.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.catalog import PolicyCatalog
from app.infrastructure.models import DemoSession
from app.services.calculations import ingest_and_calculate
from app.services.synthetic_activity import (
    build_monthly_synthetic_events,
    get_scenario,
    synthetic_idempotency_key,
)

KOREA_TIMEZONE = ZoneInfo("Asia/Seoul")


def _shifted_year_month(now: datetime, months_ago: int) -> tuple[int, int]:
    """현재 한국 기준 월에서 지정한 개월 수만큼 이전 연월을 구한다."""

    local_now = now.astimezone(KOREA_TIMEZONE)
    year = local_now.year
    month = local_now.month - months_ago
    while month <= 0:
        year -= 1
        month += 12
    return year, month


async def create_demo(
    session: AsyncSession,
    catalog: PolicyCatalog,
    request_id: str,
    scenario_code: str | None = None,
) -> tuple[DemoSession, UUID]:
    """합성 고객 세션과 현재 시각까지 도래한 날짜별 결제를 만든다."""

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

    events = []
    for months_ago in range(3, -1, -1):
        year, month = _shifted_year_month(now, months_ago)
        events.extend(
            build_monthly_synthetic_events(
                scenario,
                session_id=demo_session.id,
                user_id=user_id,
                year=year,
                month=month,
                through=now,
            )
        )

    first_replay_id: UUID | None = None
    latest_occurred_at = max(event.occurred_at for event in events)
    for event in sorted(events, key=lambda item: item.occurred_at):
        _, run, _, _ = await ingest_and_calculate(
            session,
            event,
            idempotency_key=synthetic_idempotency_key(event),
            catalog=catalog,
            request_id=request_id,
            previous_month_spend_krw=scenario.previous_month_spend_krw,
        )
        if event.occurred_at == latest_occurred_at:
            first_replay_id = run.id
    assert first_replay_id is not None
    # ingest_and_calculate의 각 commit 뒤에는 PostgreSQL RLS 사용자 문맥도 끝난다.
    # 세션 준비 완료 플래그를 갱신하기 전에 같은 사용자를 다시 설정해야 UPDATE가
    # 보안 정책에 의해 0건 처리되지 않는다.
    if session.bind is not None and session.bind.dialect.name == "postgresql":
        await session.execute(
            text("SELECT set_config('app.current_user_id', :user_id, true)"),
            {"user_id": str(user_id)},
        )
    demo_session.persona = {
        **demo_session.persona,
        "synthetic_bootstrap_complete": True,
    }
    await session.commit()
    return demo_session, first_replay_id
