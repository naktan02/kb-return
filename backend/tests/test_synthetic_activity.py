from __future__ import annotations

import json
from datetime import UTC, datetime
from uuid import uuid4

import pytest

from app.core.config import Settings
from app.services import llm_gateway
from app.services.llm_gateway import choose_synthetic_activity
from app.services.synthetic_activity import (
    SCENARIOS,
    SYNTHETIC_SOURCE_SYSTEM,
    build_synthetic_event,
    public_scenarios,
)


def test_four_scenarios_have_mixed_realistic_card_portfolios() -> None:
    assert len(SCENARIOS) == 4
    assert len(public_scenarios()) == 4
    for scenario in SCENARIOS.values():
        assert scenario.age_band
        assert scenario.gender
        assert scenario.job
        assert scenario.preferences
        assert len(scenario.activities) >= 6
        assert sum(instrument.is_kb for instrument in scenario.instruments) == 2
        assert sum(not instrument.is_kb for instrument in scenario.instruments) == 2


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
    assert [event.issuer_code.startswith("KB-") for event in events] == [
        False,
        True,
        False,
        True,
    ]
    assert all(event.amount_krw > 0 for event in events)
    assert len({event.source_event_id for event in events}) == 4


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

    monkeypatch.setattr(llm_gateway.httpx, "AsyncClient", FakeClient)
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
    assert decision.source == "LLM_JSON_SCHEMA"
    assert decision.rationale_code == "MORNING_COMMUTE"
    assert captured["endpoint"].endswith("/chat/completions")
    assert captured["payload"]["response_format"]["json_schema"]["strict"] is True
