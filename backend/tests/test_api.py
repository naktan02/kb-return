"""세션 생성부터 리플레이·카드·운영 API까지 공개 계약의 주요 흐름을 검증한다."""

from __future__ import annotations

import hashlib
import hmac
import json
import time
from uuid import uuid4

import httpx
import pytest

from app.main import app


@pytest.fixture
async def client():
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://testserver"
        ) as test_client:
            yield test_client


@pytest.mark.asyncio
async def test_demo_session_replay_and_card_catalog(client: httpx.AsyncClient) -> None:
    demo = await client.post("/api/v1/demo/session")
    assert demo.status_code == 201
    payload = demo.json()
    headers = {"Authorization": f"Bearer {payload['access_token']}"}

    replay_list = await client.get("/api/v1/user/replays", headers=headers)
    assert replay_list.status_code == 200
    assert len(replay_list.json()["items"]) == 3

    detail = await client.get(f"/api/v1/user/replays/{payload['first_replay_id']}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["candidates"][0]["card_code"] == "KB-NORI2-KBPAY"
    assert detail.json()["candidates"][0]["missed_benefit_krw"] == 2000
    assert detail.json()["transaction"]["origin_card"]["product_name"] == ("신한카드 Deep Dream")
    assert detail.json()["transaction"]["origin_card"]["benefits_inferred"] is False

    cards = await client.get("/api/v1/user/cards", headers=headers)
    assert cards.status_code == 200
    card_items = cards.json()["items"]
    assert len(card_items) >= 100
    assert sum(item["calculation_ready"] for item in card_items) == 30
    assert all(item["code"].startswith("KB-") for item in card_items)

    places = await client.get(
        "/api/v1/user/merchant-map/places",
        params={"lat": 37.4998, "lng": 127.0272, "radius_m": 3000},
        headers=headers,
    )
    assert places.status_code == 200
    assert places.json()["map_provider"] == "NAVER_MAPS"
    assert places.json()["owned_card_count"] == 2
    assert len(places.json()["items"]) >= 10
    assert {item["card_code"] for item in places.json()["items"]}.issubset(
        set(payload["user"]["owned_cards"])
    )
    assert {"cafe", "convenience", "food"}.issubset(
        {item["code"] for item in places.json()["categories"]}
    )

    headquarters_places = await client.get(
        "/api/v1/user/merchant-map/places",
        params={"lat": 37.5208718, "lng": 126.9279072, "radius_m": 3000},
        headers=headers,
    )
    assert headquarters_places.status_code == 200
    assert len(headquarters_places.json()["items"]) >= 10
    assert {
        "cafe",
        "food",
        "shopping",
        "culture",
        "transit",
    }.issubset({item["code"] for item in headquarters_places.json()["categories"]})
    assert headquarters_places.json()["items"][0]["distance_m"] < 300


@pytest.mark.asyncio
async def test_demo_session_supports_four_selectable_scenarios(
    client: httpx.AsyncClient,
) -> None:
    scenarios = await client.get("/api/v1/demo/scenarios")
    assert scenarios.status_code == 200
    assert len(scenarios.json()["items"]) == 4

    demo = await client.post(
        "/api/v1/demo/session",
        json={"scenario_code": "global_nomad"},
    )
    assert demo.status_code == 201
    assert demo.json()["user"]["scenario_code"] == "global_nomad"
    assert demo.json()["user"]["age_band"] == "30대"
    assert len(demo.json()["user"]["payment_portfolio"]) == 4
    assert {
        item["issuer_code"]
        for item in demo.json()["user"]["payment_portfolio"]
        if not item["is_kb"]
    } == {"SAMSUNG_CARD", "SHINHAN_CARD"}

    invalid = await client.post(
        "/api/v1/demo/session",
        json={"scenario_code": "unknown"},
    )
    assert invalid.status_code == 422


@pytest.mark.asyncio
async def test_payment_event_is_idempotent(client: httpx.AsyncClient) -> None:
    now = int(time.time())
    event = {
        "source_system": "TEST",
        "source_event_id": f"evt-{uuid4()}",
        "event_type": "APPROVAL",
        "user_id": str(uuid4()),
        "approval_id": f"approval-{uuid4()}",
        "occurred_at": "2026-07-29T03:00:00Z",
        "merchant_name": "테스트 카페",
        "merchant_category": "cafe",
        "mcc": "5814",
        "amount_krw": 20000,
        "actual_reward_krw": 0,
        "payment_method": "OTHER_CARD",
        "issuer_code": "OTHER",
    }
    body = json.dumps(event, separators=(",", ":")).encode()
    signature = hmac.new(
        b"test-hmac-secret",
        str(now).encode() + b"." + body,
        hashlib.sha256,
    ).hexdigest()
    headers = {
        "Content-Type": "application/json",
        "X-Timestamp": str(now),
        "X-Signature": f"sha256={signature}",
        "X-Idempotency-Key": f"idem-{uuid4()}",
    }
    first = await client.post("/api/v1/internal/payment-events", content=body, headers=headers)
    second = await client.post("/api/v1/internal/payment-events", content=body, headers=headers)
    assert first.status_code == 202
    assert second.status_code == 202
    assert first.json()["duplicate"] is False
    assert second.json()["duplicate"] is True
    assert first.json()["replay_id"] == second.json()["replay_id"]


@pytest.mark.asyncio
async def test_health_contract(client: httpx.AsyncClient) -> None:
    live = await client.get("/health/live")
    ready = await client.get("/health/ready")
    assert live.status_code == 200
    assert ready.status_code == 200
    assert ready.json()["card_policy_count"] == 30
    assert ready.json()["card_product_count"] >= 100
    assert ready.json()["comparison_card_count"] == 8
