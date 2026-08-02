"""선택한 합성 고객과 이번 달의 결제 일정을 세션으로 만든다.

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


def _month_key(value: datetime) -> tuple[int, int]:
    """거래시각을 한국 기준 월 누적값의 키로 정규화한다."""

    local_value = value.astimezone(KOREA_TIMEZONE)
    return local_value.year, local_value.month


def _previous_month_key(year: int, month: int) -> tuple[int, int]:
    if month == 1:
        return year - 1, 12
    return year, month - 1


def _recent_month_keys(year: int, month: int, count: int = 4) -> list[tuple[int, int]]:
    """현재 달을 포함한 최근 월 키를 과거부터 현재 순서로 반환한다."""

    keys: list[tuple[int, int]] = []
    cursor = (year, month)
    for _ in range(count):
        keys.append(cursor)
        cursor = _previous_month_key(*cursor)
    return list(reversed(keys))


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
    # 사용자와 결제 원장을 한 트랜잭션에서 준비한다. 중간 commit을 없애면 준비
    # 도중 실패한 세션이 남지 않고 PostgreSQL RLS 문맥도 마지막까지 유지된다.
    await session.flush()
    await session.refresh(demo_session)

    local_now = now.astimezone(KOREA_TIMEZONE)
    # 월 선택 화면에서 바로 최근 흐름을 살펴볼 수 있도록 지난 세 달과 이번 달의
    # 결제 일정을 한 번에 준비한다. 현재 달은 로그인 시각 이후 일정이 포함되지 않는다.
    events = [
        event
        for year, month in _recent_month_keys(local_now.year, local_now.month)
        for event in build_monthly_synthetic_events(
            scenario,
            session_id=demo_session.id,
            user_id=user_id,
            year=year,
            month=month,
            through=now,
        )
    ]

    first_replay_id: UUID | None = None
    latest_occurred_at = max(event.occurred_at for event in events)
    cap_usage_by_month: dict[tuple[int, int], dict[str, dict[str, int]]] = {}
    spend_by_month: dict[tuple[int, int], dict[str, int]] = {}
    for event in sorted(events, key=lambda item: item.occurred_at):
        year_month = _month_key(event.occurred_at)
        previous_year_month = _previous_month_key(*year_month)
        month_cap_usage = cap_usage_by_month.setdefault(year_month, {})
        _, run, candidates, _ = await ingest_and_calculate(
            session,
            event,
            idempotency_key=synthetic_idempotency_key(event),
            catalog=catalog,
            request_id=request_id,
            previous_month_spend_krw=scenario.previous_month_spend_krw,
            known_monthly_cap_usage=month_cap_usage,
            known_ledger_previous_spend=spend_by_month.get(previous_year_month, {}),
            commit=False,
            tenant_context_is_set=True,
            trusted_new_event=True,
            persisted_candidate_limit=5,
        )
        card_code = event.card_product_code
        if card_code in catalog.by_code:
            card_policy = catalog.by_code[card_code]
            if event.merchant_category not in card_policy.performance_exclusions:
                month_spend = spend_by_month.setdefault(year_month, {})
                month_spend[card_code] = month_spend.get(card_code, 0) + abs(event.amount_krw)
            actual_card_result = next(
                (candidate for candidate in candidates if candidate.card_code == card_code),
                None,
            )
            if actual_card_result is not None:
                card_cap_usage = month_cap_usage.setdefault(card_code, {})
                for trace in actual_card_result.traces:
                    if trace.outcome != "APPLIED":
                        continue
                    card_cap_usage[trace.rule_id] = (
                        card_cap_usage.get(trace.rule_id, 0)
                        + trace.applied_benefit_krw
                    )
        if event.occurred_at == latest_occurred_at:
            first_replay_id = run.id
    assert first_replay_id is not None
    demo_session.persona = {
        **demo_session.persona,
        "synthetic_bootstrap_complete": True,
    }
    await session.commit()
    return demo_session, first_replay_id
