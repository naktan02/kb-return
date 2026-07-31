"""합성 소비 봇의 허용 활동 선택, 중복 방지, LLM 폴백을 검증한다."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest

from app.core.config import Settings
from app.domain.comparison_catalog import get_comparison_catalog
from app.infrastructure import llm_client
from app.services.llm_gateway import choose_synthetic_activity
from app.services.synthetic_activity import (
    SCENARIOS,
    SYNTHETIC_DATASET_VERSION,
    SYNTHETIC_SOURCE_SYSTEM,
    build_monthly_synthetic_events,
    build_synthetic_event,
    public_scenarios,
    synthetic_idempotency_key,
)


def test_four_scenarios_have_mixed_realistic_card_portfolios() -> None:
    assert len(SCENARIOS) == 4
    assert len(public_scenarios()) == 4
    assert SCENARIOS["global_nomad"].display_name == "이유진"
    comparison_catalog = get_comparison_catalog()
    assert len(comparison_catalog.cards) == 8
    assert {card.issuer_code for card in comparison_catalog.cards} == {
        "SAMSUNG_CARD",
        "SHINHAN_CARD",
    }
    for scenario in SCENARIOS.values():
        assert scenario.age_band
        assert scenario.gender
        assert scenario.job
        assert scenario.preferences
        assert scenario.lifestyle_summary.endswith(("요.", "아요.", "어요."))
        assert len(scenario.activities) >= 6
        assert 3 <= sum(instrument.is_kb for instrument in scenario.instruments) <= 4
        assert sum(not instrument.is_kb for instrument in scenario.instruments) == 2
        assert all(
            instrument.product_code in comparison_catalog.by_code
            for instrument in scenario.instruments
            if not instrument.is_kb
        )


def test_synthetic_events_rotate_kb_and_comparison_cards() -> None:
    scenario = SCENARIOS["young_professional"]
    session_id = uuid4()
    user_id = uuid4()
    events = [
        build_synthetic_event(
            scenario,
            session_id=session_id,
            user_id=user_id,
            sequence=sequence,
            occurred_at=datetime(2026, 7, 29, sequence, tzinfo=UTC),
        )
        for sequence in range(4)
    ]

    assert {event.source_system for event in events} == {SYNTHETIC_SOURCE_SYSTEM}
    assert [event.issuer_code == "KB_CARD" for event in events] == [False, True, False, True]
    assert all(event.amount_krw > 0 for event in events)
    assert len({event.source_event_id for event in events}) == 4


def test_monthly_schedule_is_profile_specific_bounded_and_repeatable() -> None:
    session_id = uuid4()
    user_id = uuid4()
    month_end = datetime(2026, 7, 31, 23, 59, tzinfo=ZoneInfo("Asia/Seoul"))
    monthly_totals: dict[str, int] = {}

    for scenario in SCENARIOS.values():
        first = build_monthly_synthetic_events(
            scenario,
            session_id=session_id,
            user_id=user_id,
            year=2026,
            month=7,
            through=month_end,
        )
        second = build_monthly_synthetic_events(
            scenario,
            session_id=session_id,
            user_id=user_id,
            year=2026,
            month=7,
            through=month_end,
        )

        assert len(first) == 31
        assert [event.model_dump() for event in first] == [event.model_dump() for event in second]
        assert (
            len({event.occurred_at.astimezone(ZoneInfo("Asia/Seoul")).day for event in first}) == 31
        )
        assert len({event.merchant_name for event in first}) >= 6
        assert len({event.source_event_id for event in first}) == 31
        assert all(SYNTHETIC_DATASET_VERSION in event.source_event_id for event in first)
        assert all(len(synthetic_idempotency_key(event)) <= 120 for event in first)
        total = sum(event.amount_krw for event in first)
        monthly_totals[scenario.code] = total
        assert scenario.previous_month_spend_krw * 96 // 100 <= total
        assert total <= scenario.previous_month_spend_krw * 104 // 100 + 100
        assert sum(event.actual_reward_krw or 0 for event in first) <= total // 10

    assert len(set(monthly_totals.values())) == len(SCENARIOS)


def test_current_month_schedule_contains_only_transactions_due_by_current_time() -> None:
    scenario = SCENARIOS["young_professional"]
    cutoff = datetime(2026, 7, 15, 12, 0, tzinfo=ZoneInfo("Asia/Seoul"))
    events = build_monthly_synthetic_events(
        scenario,
        session_id=uuid4(),
        user_id=uuid4(),
        year=2026,
        month=7,
        through=cutoff,
    )

    assert 14 <= len(events) <= 15
    assert all(event.occurred_at <= cutoff for event in events)
    assert max(event.occurred_at.astimezone(ZoneInfo("Asia/Seoul")).day for event in events) <= 15


def test_month_start_always_has_one_due_transaction_for_demo_entry() -> None:
    scenario = SCENARIOS["young_professional"]
    cutoff = datetime(2026, 8, 1, 0, 1, tzinfo=ZoneInfo("Asia/Seoul"))

    events = build_monthly_synthetic_events(
        scenario,
        session_id=uuid4(),
        user_id=uuid4(),
        year=2026,
        month=8,
        through=cutoff,
    )

    assert len(events) == 1
    assert events[0].occurred_at.astimezone(ZoneInfo("Asia/Seoul")) == datetime(
        2026,
        8,
        1,
        0,
        0,
        tzinfo=ZoneInfo("Asia/Seoul"),
    )


@pytest.mark.asyncio
async def test_ai_selector_uses_local_context_model_when_llm_is_disabled() -> None:
    decision = await choose_synthetic_activity(
        Settings(llm_enabled=False),
        persona={"scenario_code": "young_professional"},
        activities=[{"activity_index": 0}, {"activity_index": 1}],
        sequence=3,
        hour_kst=9,
    )

    assert decision.activity_index == 1
    assert decision.source == "LOCAL_CONTEXT_MODEL"
    assert decision.model.startswith("kbreturn-contextual-ranker.")
    assert 0 < decision.confidence < 1


@pytest.mark.asyncio
async def test_ai_selector_accepts_only_schema_valid_allowed_index(monkeypatch) -> None:
    captured: dict = {}

    class FakeResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return {
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "activity_index": 1,
                                    "confidence": 0.87,
                                    "rationale_code": "MORNING_COMMUTE",
                                }
                            )
                        }
                    }
                ]
            }

    class FakeClient:
        def __init__(self, **_kwargs) -> None:
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args) -> None:
            return None

        async def post(self, endpoint: str, *, json: dict, headers: dict):
            captured.update(endpoint=endpoint, payload=json, headers=headers)
            return FakeResponse()

    monkeypatch.setattr(llm_client.httpx, "AsyncClient", FakeClient)
    decision = await choose_synthetic_activity(
        Settings(
            llm_enabled=True,
            llm_base_url="https://approved-llm.example/v1",
            llm_api_key="test-key",
            llm_model="approved-model",
        ),
        persona={"scenario_code": "global_nomad"},
        activities=[
            {"activity_index": 0, "category": "transit"},
            {"activity_index": 1, "category": "travel"},
        ],
        sequence=4,
        hour_kst=7,
    )

    assert decision.activity_index == 1
    assert decision.source == "OPENAI_STRUCTURED_ACTIVITY"
    assert decision.rationale_code == "MORNING_COMMUTE"
    assert captured["endpoint"].endswith("/chat/completions")
    assert captured["payload"]["response_format"]["json_schema"]["strict"] is True
