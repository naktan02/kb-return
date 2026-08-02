"""KB Re:Turn의 HTTP API를 사용자 업무 흐름 순서로 조립한다.

이 모듈은 인증된 입력을 애플리케이션 서비스에 전달하고 화면용 응답을 만드는
어댑터다. 혜택 금액은 여기서 계산하지 않으며, 정책 판정은 반드시
``BenefitEngine`` 또는 해당 서비스를 거친 결과만 사용한다.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import math
from datetime import UTC, datetime
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from fastapi.responses import Response, StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import current_user_id
from app.core.config import get_settings
from app.core.security import issue_access_token, verify_event_signature
from app.domain.catalog import get_catalog
from app.domain.cohorts import PUBLIC_SOURCE_LEDGER, build_benefit_cohorts
from app.domain.comparison_catalog import (
    get_comparison_catalog,
    unknown_transaction_card,
)
from app.domain.demo_dataset import SYNTHETIC_DATASET_VERSION
from app.domain.engine import BenefitEngine
from app.domain.merchant_taxonomy import normalize_merchant_category
from app.domain.product_catalog import get_product_catalog
from app.domain.types import (
    CoachPlanRequest,
    DemoSessionRequest,
    DemoSessionResponse,
    PaymentEventIn,
    PublicMerchantSyncRequest,
    RecommendationEventIn,
    TransactionContext,
)
from app.infrastructure.db import get_session
from app.infrastructure.models import (
    AuditEvent,
    BenefitCalculationEntry,
    BenefitCalculationRun,
    DemoSession,
    MerchantPlace,
    OutboxMessage,
    PaymentTransactionEvent,
    PublicMerchantSyncRun,
    RecommendationEvent,
)
from app.services.calculations import (
    get_replay_detail,
    get_replay_rows,
    ingest_and_calculate,
)
from app.services.coach import build_coach_plan, build_coach_refusal
from app.services.coach_ai import interpret_coach_prompt
from app.services.demo import create_demo
from app.services.map_merchant_ledger import nearby_map_merchant_places
from app.services.naver_static_map import (
    NaverStaticMapUnavailable,
    fetch_naver_static_map,
)
from app.services.portfolio import (
    build_briefing,
    build_navigator_state,
    build_navigator_state_from_ledger,
)
from app.services.portfolio_simulation import (
    simulate_kb_card_options,
    simulate_owned_portfolio,
)
from app.services.synthetic_activity import public_scenarios

router = APIRouter()
KOREA_TIMEZONE = ZoneInfo("Asia/Seoul")


# ---------------------------------------------------------------------------
# 공통 응답 어댑터
# ---------------------------------------------------------------------------
def request_id_of(request: Request) -> str:
    """미들웨어가 만든 요청 ID를 사용하고, 단위 호출 환경에서만 새 값을 만든다."""

    return str(getattr(request.state, "request_id", uuid4()))


def _as_utc(value: datetime) -> datetime:
    """SQLite가 시간대 없이 돌려준 테스트 시각도 UTC 원장값으로 복원한다."""

    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def transaction_card_view(transaction: PaymentTransactionEvent) -> dict:
    """원장에 저장된 카드 식별자를 고객에게 공개 가능한 형태로 제한한다.

    초기 스키마에서는 ``issuer_code``에 상품 코드가 저장된 행이 있다. 원장 행을
    수정하지 않고도 과거 내역을 설명할 수 있도록 읽기 시점에만 호환 규칙을 둔다.
    """

    comparison_catalog = get_comparison_catalog()
    # 과거 원장의 issuer_code 상품 코드를 읽는 호환 분기다. 신규 저장은
    # card_product_code를 사용하며, 이 분기를 쓰기 로직으로 되돌리지 않는다.
    product_code = transaction.card_product_code or (
        transaction.issuer_code if transaction.issuer_code in comparison_catalog.by_code else None
    )
    if product_code and product_code in comparison_catalog.by_code:
        return comparison_catalog.by_code[product_code].public_view()
    if product_code and product_code in get_catalog().by_code:
        product = get_catalog().by_code[product_code]
        return {
            "issuer_code": "KB_CARD",
            "issuer_name": "KB국민카드",
            "product_code": product.code,
            "product_name": product.name,
            "display_name": product.name,
            "disclosure_scope": "CUSTOMER_OWNED_TRANSACTION",
            "benefits_inferred": False,
            "source_url": product.source_url,
        }
    return unknown_transaction_card(transaction.issuer_code)


# ---------------------------------------------------------------------------
# 살펴보기 진입: 합성 고객 선택과 독립 세션 발급
# ---------------------------------------------------------------------------
@router.post("/demo/session", response_model=DemoSessionResponse, status_code=201)
async def demo_session(
    request: Request,
    payload: DemoSessionRequest | None = None,
    session: AsyncSession = Depends(get_session),
) -> DemoSessionResponse:
    if not get_settings().demo_mode:
        raise HTTPException(status_code=404, detail="데모 모드가 비활성화되어 있습니다.")
    created, first_replay_id = await create_demo(
        session,
        get_catalog(),
        request_id_of(request),
        scenario_code=payload.scenario_code if payload else "young_professional",
    )
    token, expires_at = issue_access_token(created.user_id, created.id)
    return DemoSessionResponse(
        access_token=token,
        expires_at=expires_at,
        dataset_version=SYNTHETIC_DATASET_VERSION,
        user={
            "id": str(created.user_id),
            "name": created.display_name,
            **created.persona,
        },
        first_replay_id=first_replay_id,
    )


@router.get("/demo/scenarios")
async def demo_scenarios() -> dict:
    return {"items": public_scenarios(), "synthetic": True}


# ---------------------------------------------------------------------------
# 결제 이벤트 수신: 서명 검증 후 단일 업무 트랜잭션으로 인계
# ---------------------------------------------------------------------------
@router.post("/internal/payment-events", status_code=202)
async def payment_events(
    request: Request,
    x_signature: str | None = Header(default=None),
    x_timestamp: str | None = Header(default=None),
    x_idempotency_key: str | None = Header(default=None),
    session: AsyncSession = Depends(get_session),
) -> dict:
    body = await request.body()
    verify_event_signature(body, x_signature, x_timestamp, x_idempotency_key)
    try:
        event = PaymentEventIn.model_validate_json(body)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    transaction, run, candidates, duplicated = await ingest_and_calculate(
        session,
        event,
        idempotency_key=x_idempotency_key or "",
        catalog=get_catalog(),
        request_id=request_id_of(request),
    )
    return {
        "accepted": True,
        "duplicate": duplicated,
        "transaction_id": transaction.id,
        "replay_id": run.id,
        "state": run.calculation_state,
        "top_candidate": candidates[0].model_dump(mode="json") if candidates else None,
        "request_id": request_id_of(request),
    }


# ---------------------------------------------------------------------------
# 놓친 혜택: 목록은 가볍게, 상세는 정책 근거와 계산 해시까지 제공
# ---------------------------------------------------------------------------
@router.get("/user/replays")
async def replays(
    ym: str | None = Query(default=None, pattern=r"^\d{4}-\d{2}$"),
    user_id: UUID = Depends(current_user_id),
    session: AsyncSession = Depends(get_session),
) -> dict:
    rows = await get_replay_rows(session, user_id)
    available_months = sorted(
        {
            _as_utc(transaction.occurred_at).astimezone(KOREA_TIMEZONE).strftime("%Y-%m")
            for _, transaction in rows
        },
        reverse=True,
    )
    selected_month = ym or (available_months[0] if available_months else None)
    if selected_month is None:
        raise HTTPException(status_code=404, detail="결제 리플레이가 없습니다.")
    if selected_month not in available_months:
        raise HTTPException(status_code=404, detail="선택한 달의 결제 리플레이가 없습니다.")
    rows = [
        (run, transaction)
        for run, transaction in rows
        if _as_utc(transaction.occurred_at).astimezone(KOREA_TIMEZONE).strftime("%Y-%m")
        == selected_month
    ]
    demo_session = await session.scalar(
        select(DemoSession)
        .where(DemoSession.user_id == user_id)
        .order_by(DemoSession.created_at.desc())
    )
    persona = demo_session.persona if demo_session else {}
    items = []
    for run, transaction in rows:
        items.append(
            {
                "id": run.id,
                "transaction_id": transaction.id,
                "occurred_at": _as_utc(transaction.occurred_at),
                "merchant_name": transaction.merchant_name,
                "merchant_category": transaction.merchant_category,
                "amount_krw": transaction.amount_krw,
                "actual_reward_krw": transaction.actual_reward_krw,
                "issuer_code": transaction.issuer_code,
                "card_product_code": transaction.card_product_code,
                "origin_card": transaction_card_view(transaction),
                "source_system": transaction.source_system,
                "synthetic": transaction.source_system == "SYNTHETIC_ACTIVITY_BOT",
                "comparison_available": run.comparison_available,
                "top_card_code": run.top_card_code,
                "top_card_name": (
                    get_catalog().by_code[run.top_card_code].name if run.top_card_code else None
                ),
                "missed_benefit_krw": run.top_missed_benefit_krw,
                "state": run.calculation_state,
                "policy_snapshot": run.policy_snapshot,
            }
        )
    navigator_state = build_navigator_state(persona, get_catalog())
    monthly_missed_benefit_krw = sum(int(item["missed_benefit_krw"] or 0) for item in items)
    monthly_captured_benefit_krw = sum(int(item["actual_reward_krw"] or 0) for item in items)
    monthly_potential_benefit_krw = monthly_captured_benefit_krw + monthly_missed_benefit_krw
    benefit_capture_rate = (
        round(monthly_captured_benefit_krw * 100 / monthly_potential_benefit_krw)
        if monthly_potential_benefit_krw
        else 0
    )
    return {
        "selected_month": selected_month,
        "available_months": [
            {
                "value": month,
                "label": f"{month[:4]}년 {int(month[5:])}월",
            }
            for month in available_months
        ],
        "items": items,
        "summary": {
            "monthly_missed_benefit_krw": monthly_missed_benefit_krw,
            "monthly_captured_benefit_krw": monthly_captured_benefit_krw,
            "monthly_potential_benefit_krw": monthly_potential_benefit_krw,
            "benefit_capture_rate": benefit_capture_rate,
            "replay_count": len(items),
            "as_of": datetime.now(UTC),
        },
        "briefing": build_briefing(
            persona=persona,
            navigator_state=navigator_state,
            recent_replays=items,
        ),
    }


@router.get("/user/replays/{replay_id}")
async def replay_detail(
    replay_id: UUID,
    user_id: UUID = Depends(current_user_id),
    session: AsyncSession = Depends(get_session),
) -> dict:
    detail = await get_replay_detail(session, user_id, replay_id, get_catalog())
    if detail is None:
        raise HTTPException(status_code=404, detail="혜택 리플레이를 찾을 수 없습니다.")
    run, transaction, candidates = detail
    return {
        "id": run.id,
        "transaction": {
            "id": transaction.id,
            "approval_id": transaction.approval_id,
            "occurred_at": _as_utc(transaction.occurred_at),
            "merchant_name": transaction.merchant_name,
            "merchant_category": transaction.merchant_category,
            "amount_krw": transaction.amount_krw,
            "actual_reward_krw": transaction.actual_reward_krw,
            "issuer_code": transaction.issuer_code,
            "card_product_code": transaction.card_product_code,
            "origin_card": transaction_card_view(transaction),
            "state": run.calculation_state,
        },
        "comparison_available": run.comparison_available,
        "policy_snapshot": run.policy_snapshot,
        "input_hash": run.input_hash,
        "output_hash": run.output_hash,
        "candidates": [candidate.model_dump(mode="json") for candidate in candidates[:10]],
        "calculation_notice": (
            "지난 결제에서 받은 혜택과 KB카드로 받을 수 있었던 혜택을 한눈에 볼 수 있어요."
            if run.comparison_available
            else "지난 결제에서 받은 혜택을 확인할 수 없어 이번에는 비교하지 않았어요."
        ),
    }


# ---------------------------------------------------------------------------
# 혜택 내비게이터
#
# 현재는 시나리오의 보유 카드·이용금액을 읽기 응답으로 제공한다. 실제 원장 연계
# 시에도 응답 계약은 유지하고, 계산은 별도 서비스에서 만든 월간 투영을 사용한다.
# ---------------------------------------------------------------------------
@router.get("/user/navigator")
async def navigator(
    user_id: UUID = Depends(current_user_id),
    session: AsyncSession = Depends(get_session),
) -> dict:
    demo_session = await session.scalar(
        select(DemoSession)
        .where(DemoSession.user_id == user_id)
        .order_by(DemoSession.created_at.desc())
    )
    persona = demo_session.persona if demo_session else {}
    state = await build_navigator_state_from_ledger(
        session,
        user_id=user_id,
        persona=persona,
        catalog=get_catalog(),
    )
    return {
        "as_of": datetime.now(UTC),
        **state,
    }


@router.get("/user/portfolio/optimization")
async def portfolio_optimization(
    user_id: UUID = Depends(current_user_id),
    session: AsyncSession = Depends(get_session),
) -> dict:
    demo_session = await session.scalar(
        select(DemoSession)
        .where(DemoSession.user_id == user_id)
        .order_by(DemoSession.created_at.desc())
    )
    return await simulate_owned_portfolio(
        session,
        user_id=user_id,
        persona=demo_session.persona if demo_session else {},
        catalog=get_catalog(),
    )


@router.get("/user/portfolio/kb-options")
async def kb_card_options(
    months: int = Query(default=3, ge=1, le=3),
    user_id: UUID = Depends(current_user_id),
    session: AsyncSession = Depends(get_session),
) -> dict:
    demo_session = await session.scalar(
        select(DemoSession)
        .where(DemoSession.user_id == user_id)
        .order_by(DemoSession.created_at.desc())
    )
    return await simulate_kb_card_options(
        session,
        user_id=user_id,
        persona=demo_session.persona if demo_session else {},
        catalog=get_catalog(),
        months=months,
    )


# 지도에서 공공데이터가 아직 적재되지 않았거나 좌표가 부족한 경우에도 핵심 흐름을
# 확인할 수 있게 유지하는 검수된 기준 가맹점이다. 실제 응답에서는 DB 가맹점과
# 합친 뒤 거리·업종 필터를 동일하게 적용하며, 이 목록을 실제 통계로 세지 않는다.
PLACES = [
    {
        "id": "place-starbucks-gangnam",
        "name": "스타벅스 강남R점",
        "category": "카페",
        "merchant_category": "cafe",
        "lat": 37.49812,
        "lng": 127.02761,
        "distance_m": 180,
        "recommended_card": "My WE:SH 카드",
        "card_code": "KB-MY-WISH",
        "estimated_benefit_krw": 1200,
        "reason": "KB Pay로 결제하면 남은 할인한도 안에서 10% 할인",
    },
    {
        "id": "place-cu-gangnam",
        "name": "CU 강남대로점",
        "category": "편의점",
        "merchant_category": "convenience",
        "lat": 37.49742,
        "lng": 127.02912,
        "distance_m": 260,
        "recommended_card": "My WE:SH 카드",
        "card_code": "KB-MY-WISH",
        "estimated_benefit_krw": 800,
        "reason": "음식·편의 할인한도가 1,400원 남아 있어요",
    },
    {
        "id": "place-sinnonhyeon",
        "name": "신논현역",
        "category": "대중교통",
        "merchant_category": "transit",
        "lat": 37.50473,
        "lng": 127.02537,
        "distance_m": 520,
        "recommended_card": "K-패스카드",
        "card_code": "KB-KPASS-CREDIT",
        "estimated_benefit_krw": 1450,
        "reason": "대중교통 10% 할인과 K-패스 환급을 함께 확인하세요",
    },
    {
        "id": "place-twosome-gangnam",
        "name": "투썸플레이스 강남역점",
        "category": "카페",
        "merchant_category": "cafe",
        "lat": 37.49776,
        "lng": 127.02562,
    },
    {
        "id": "place-mega-gangnam",
        "name": "메가MGC커피 강남역점",
        "category": "카페",
        "merchant_category": "cafe",
        "lat": 37.50046,
        "lng": 127.02814,
    },
    {
        "id": "place-gs25-gangnam",
        "name": "GS25 강남스타점",
        "category": "편의점",
        "merchant_category": "convenience",
        "lat": 37.49911,
        "lng": 127.03015,
    },
    {
        "id": "place-emart24-gangnam",
        "name": "이마트24 강남센터점",
        "category": "편의점",
        "merchant_category": "convenience",
        "lat": 37.50143,
        "lng": 127.02618,
    },
    {
        "id": "place-shakeshack-gangnam",
        "name": "쉐이크쉑 강남점",
        "category": "음식점",
        "merchant_category": "food",
        "lat": 37.50256,
        "lng": 127.02579,
    },
    {
        "id": "place-oliveyoung-gangnam",
        "name": "올리브영 강남타운",
        "category": "쇼핑",
        "merchant_category": "shopping",
        "lat": 37.50091,
        "lng": 127.02696,
    },
    {
        "id": "place-daiso-gangnam",
        "name": "다이소 강남고속터미널점",
        "category": "쇼핑",
        "merchant_category": "shopping",
        "lat": 37.50432,
        "lng": 127.02348,
    },
    {
        "id": "place-kyobo-gangnam",
        "name": "교보문고 강남점",
        "category": "문화",
        "merchant_category": "culture",
        "lat": 37.50386,
        "lng": 127.02404,
    },
    {
        "id": "place-clinic-gangnam",
        "name": "강남연세의원",
        "category": "병원·약국",
        "merchant_category": "healthcare",
        "lat": 37.49684,
        "lng": 127.02853,
    },
    {
        "id": "place-cafe-ood-yeouido",
        "name": "카페 오오디",
        "category": "카페",
        "merchant_category": "cafe",
        "lat": 37.5207633,
        "lng": 126.9291485,
    },
    {
        "id": "place-mass-coffee-yeouido",
        "name": "매스커피 여의도점",
        "category": "카페",
        "merchant_category": "cafe",
        "lat": 37.52091,
        "lng": 126.92931,
    },
    {
        "id": "place-katsu8-ifc",
        "name": "카츠8 IFC몰점",
        "category": "음식점",
        "merchant_category": "food",
        "lat": 37.52519,
        "lng": 126.92596,
    },
    {
        "id": "place-terarosa-ifc",
        "name": "테라로사 IFC몰점",
        "category": "카페",
        "merchant_category": "cafe",
        "lat": 37.52578,
        "lng": 126.92607,
    },
    {
        "id": "place-godiva-ifc",
        "name": "고디바 IFC몰점",
        "category": "카페",
        "merchant_category": "cafe",
        "lat": 37.52584,
        "lng": 126.92695,
    },
    {
        "id": "place-oliveyoung-ifc",
        "name": "올리브영 IFC몰점",
        "category": "쇼핑",
        "merchant_category": "shopping",
        "lat": 37.52505,
        "lng": 126.9268,
    },
    {
        "id": "place-cgv-yeouido",
        "name": "CGV 여의도",
        "category": "문화",
        "merchant_category": "culture",
        "lat": 37.52546,
        "lng": 126.92718,
    },
    {
        "id": "place-ifc-mall",
        "name": "IFC몰",
        "category": "쇼핑",
        "merchant_category": "shopping",
        "lat": 37.5255723,
        "lng": 126.9266143,
    },
    {
        "id": "place-the-hyundai-seoul",
        "name": "더현대 서울",
        "category": "쇼핑",
        "merchant_category": "shopping",
        "lat": 37.5266691,
        "lng": 126.9271941,
    },
    {
        "id": "place-yeouido-station",
        "name": "여의도역",
        "category": "대중교통",
        "merchant_category": "transit",
        "lat": 37.5219069,
        "lng": 126.9239689,
    },
]


def distance_meters(lat1: float, lng1: float, lat2: float, lng2: float) -> int:
    """두 위경도 사이의 대권거리를 미터 정수로 반환한다.

    반경 필터용 계산이므로 지구를 구로 보는 Haversine 공식을 사용한다. 경로 안내나
    과금 거리처럼 도로망 정밀도가 필요한 용도로 재사용하지 않는다.
    """

    earth_radius_m = 6_371_000
    lat_delta = math.radians(lat2 - lat1)
    lng_delta = math.radians(lng2 - lng1)
    a = (
        math.sin(lat_delta / 2) ** 2
        + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(lng_delta / 2) ** 2
    )
    return round(earth_radius_m * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a)))


def owned_card_recommendation(
    owned_cards: list[str],
    merchant_category: str,
) -> tuple[str, str, int, str, str]:
    """신규 발급 후보가 아닌 고객의 보유 KB카드 안에서 한 장을 고른다.

    지도는 아직 결제금액을 알 수 없으므로 업종별 대표 금액으로 혜택 방향만
    비교한다. 결제 직전 최종 한도·가맹점 분류 확인이 필요하다는 문구를 응답에
    함께 제공한다.
    """

    catalog = get_catalog()
    valid_cards = [catalog.by_code[code] for code in owned_cards if code in catalog.by_code]
    if not valid_cards:
        valid_cards = [catalog.cards[0]]
    representative_amounts = {
        "cafe": 12_000,
        "convenience": 15_000,
        "food": 45_000,
        "grocery": 90_000,
        "healthcare": 50_000,
        "bakery": 18_000,
        "beauty": 55_000,
        "gas": 70_000,
        "automotive": 80_000,
        "pets": 55_000,
        "education": 120_000,
        "travel": 180_000,
        "accommodation": 180_000,
        "sports": 60_000,
        "leisure": 60_000,
        "living": 60_000,
        "telecom": 75_000,
        "delivery": 32_000,
        "culture": 30_000,
        "shopping": 70_000,
        "transit": 18_000,
        "local": 35_000,
    }
    transaction = TransactionContext(
        merchant_name="지도 가맹점 사전 비교",
        merchant_category=merchant_category,
        amount_krw=representative_amounts.get(merchant_category, 35_000),
        actual_reward_krw=0,
        payment_method="KB_PAY",
        previous_month_spend_krw=450_000,
    )
    engine = BenefitEngine(catalog)
    results = [
        engine.evaluate_card(card, transaction)
        for card in valid_cards
        if card.recommendation_eligible
    ]
    if not results:
        results = [engine.evaluate_card(card, transaction) for card in valid_cards]
    best = max(results, key=lambda item: item.expected_benefit_krw)
    reason = (
        "지금 가진 카드 중 여기서 가장 잘 맞는 카드를 골라 봤어요."
        if best.expected_benefit_krw
        else "지금 가진 카드 중 여기에서 먼저 써 볼 카드를 골라 봤어요."
    )
    applied_traces = [
        trace
        for trace in best.traces
        if trace.outcome == "APPLIED" and trace.applied_benefit_krw > 0
    ]
    benefit_name = (
        max(applied_traces, key=lambda trace: trace.applied_benefit_krw).label
        if applied_traces
        else "이 매장에서 받을 수 있는 카드 혜택"
    )
    return (
        best.card_code,
        best.card_name,
        best.expected_benefit_krw,
        reason,
        benefit_name,
    )


# ---------------------------------------------------------------------------
# 주변 혜택처: 공공데이터 + 기준 가맹점 → 거리·업종 → 보유 카드 1순위
# ---------------------------------------------------------------------------
@router.get("/user/merchant-map/places")
async def merchant_places(
    user_id: UUID = Depends(current_user_id),
    session: AsyncSession = Depends(get_session),
    lat: float = Query(default=37.5208718, ge=33.0, le=39.0),
    lng: float = Query(default=126.9279072, ge=124.0, le=132.0),
    radius_m: int = Query(default=3000, ge=500, le=10000),
    category: str | None = Query(default=None, max_length=30),
) -> dict:
    demo_session = await session.scalar(
        select(DemoSession)
        .where(DemoSession.user_id == user_id)
        .order_by(DemoSession.created_at.desc())
    )
    owned_cards = list((demo_session.persona if demo_session else {}).get("owned_cards", []))
    public_rows = (
        await session.scalars(
            select(MerchantPlace)
            .where(
                MerchantPlace.active.is_(True),
                MerchantPlace.latitude.is_not(None),
                MerchantPlace.longitude.is_not(None),
            )
            .order_by(MerchantPlace.updated_at.desc())
            .limit(500)
        )
    ).all()
    # 별도 가맹점 DB는 지도 후보 보강에만 사용한다. 외부 원장의 버전 고정 읽기
    # API를 거치며 Re:Turn의 결제·정책·혜택 원장과 DB 소유권을 공유하지 않는다.
    ledger_rows = await nearby_map_merchant_places(
        get_settings(),
        lat=lat,
        lng=lng,
        radius_m=radius_m,
    )
    # 출처가 다른 세 목록을 같은 내부 모양으로 맞춘 뒤 필터와 추천을 한 번만
    # 적용한다. 어느 출처든 업종·거리·보유카드 판정 기준은 동일해야 한다.
    raw_items = [dict(item) for item in PLACES]
    for row in public_rows:
        category_code, category_label = normalize_merchant_category(
            row.merchant_category,
            row.display_name,
        )
        raw_items.append(
            {
                "id": f"public-{row.id}",
                "name": row.display_name,
                "category": category_label,
                "merchant_category": category_code,
                "lat": float(row.latitude),
                "lng": float(row.longitude),
                "source": "KOMSCO_CARD_FRANCHISES_V3",
                "provenance": row.provenance[-1:] if row.provenance else [],
            }
        )
    raw_items.extend(ledger_rows)
    enriched_items = []
    category_counts: dict[str, dict[str, str | int]] = {}
    for item in raw_items:
        category_code, category_label = normalize_merchant_category(
            item.get("merchant_category"),
            item["name"],
        )
        # 분류 근거가 부족한 가맹점은 넓은 임시 분류로 노출하지 않는다. 잘못된
        # 업종으로 카드 혜택을 안내하는 것보다 검수 가능한 매장만 보여주는 편이
        # 사용자 판단과 정책 계산 모두에 안전하다.
        if category_code == "local":
            continue
        item["merchant_category"] = category_code
        item["category"] = category_label
        distance = distance_meters(lat, lng, float(item["lat"]), float(item["lng"]))
        if distance > radius_m:
            continue
        # 카테고리 개수는 선택된 카테고리가 아니라 전체 반경을 기준으로 계산한다.
        # 사용자가 필터를 바꿔도 탭의 숫자가 흔들리지 않게 하기 위한 순서다.
        category_entry = category_counts.setdefault(
            category_code,
            {"code": category_code, "label": category_label, "count": 0},
        )
        category_entry["count"] = int(category_entry["count"]) + 1
        if category and category != "all" and category_code != category:
            continue
        card_code, card_name, benefit_krw, reason, benefit_name = owned_card_recommendation(
            owned_cards,
            category_code,
        )
        product_profile = get_product_catalog().by_code.get(card_code)
        enriched_items.append(
            {
                **item,
                "distance_m": distance,
                "recommended_card": card_name,
                "card_code": card_code,
                "card_image_url": (product_profile.image_url if product_profile else None),
                "estimated_benefit_krw": benefit_krw,
                "benefit_name": benefit_name,
                "reason": reason,
            }
        )
    # 상권 중심 좌표는 실제 점포 좌표보다 후순위로 둔다. 가까운 실제 점포를 먼저
    # 보여주되 별도 원장이 제공한 넓은 지역의 탐색 후보도 잃지 않는다.
    enriched_items.sort(
        key=lambda item: (
            item.get("location_precision") == "AREA_CENTER",
            item["distance_m"],
        )
    )
    return {
        "center": {"lat": lat, "lng": lng},
        "radius_m": radius_m,
        "items": enriched_items[:150],
        "categories": sorted(category_counts.values(), key=lambda item: str(item["label"])),
        "owned_card_count": len(owned_cards),
        "map_provider": "NAVER_MAPS",
        "public_data": {
            "source": "한국조폐공사 카드 가맹점 기본정보",
            "integrated_count": len(public_rows),
            "notice": "위치가 확인된 주변 매장만 보여드려요.",
        },
        "map_merchant_ledger": {
            "integrated_count": len(ledger_rows),
            "connected": bool(ledger_rows),
        },
    }


# 정적 지도는 Client Secret을 브라우저에 보내지 않는 서버 폴백이다. ETag와 짧은
# 캐시를 두어 지도 SDK 장애 중에도 매 요청마다 외부 API를 호출하지 않게 한다.
@router.get(
    "/public/naver-map/static",
    response_class=Response,
    responses={
        200: {"content": {"image/png": {}}, "description": "NAVER static map"},
        503: {"description": "Map image temporarily unavailable"},
    },
)
async def naver_static_map(
    lat: float = Query(ge=33.0, le=39.0),
    lng: float = Query(ge=124.0, le=132.0),
    selected_lat: float | None = Query(default=None, ge=33.0, le=39.0),
    selected_lng: float | None = Query(default=None, ge=124.0, le=132.0),
) -> Response:
    settings = get_settings()
    try:
        image = await fetch_naver_static_map(
            client_id=settings.naver_maps_client_id,
            client_secret=settings.naver_maps_client_secret.get_secret_value(),
            center_lat=lat,
            center_lng=lng,
            selected_lat=selected_lat,
            selected_lng=selected_lng,
        )
    except NaverStaticMapUnavailable as exc:
        raise HTTPException(
            status_code=503,
            detail="지도를 잠시 불러오지 못했습니다.",
        ) from exc
    etag = hashlib.sha256(image).hexdigest()[:24]
    return Response(
        content=image,
        media_type="image/png",
        headers={
            "Cache-Control": "public, max-age=300, stale-if-error=86400",
            "ETag": f'"{etag}"',
        },
    )


@router.get("/user/merchant-map/places/{place_id}/recommendations")
async def merchant_recommendation(place_id: str, user_id: UUID = Depends(current_user_id)) -> dict:
    _ = user_id
    place = next((item for item in PLACES if item["id"] == place_id), None)
    if place is None:
        raise HTTPException(status_code=404, detail="가맹점을 찾을 수 없습니다.")
    return {
        "place": place,
        "owned_card_only": True,
        "remaining_cap_checked_at": datetime.now(UTC),
        "notice": "결제 전 실제 가맹점 업종과 잔여한도를 확인하세요.",
    }


# ---------------------------------------------------------------------------
# 소비 코치와 월간 리포트
# ---------------------------------------------------------------------------
@router.post("/user/coach/plans")
async def coach_plan(
    payload: CoachPlanRequest,
    request: Request,
    user_id: UUID = Depends(current_user_id),
    session: AsyncSession = Depends(get_session),
) -> dict:
    settings = get_settings()
    interpretation = await interpret_coach_prompt(settings, payload.prompt)
    ai_metadata = {
        "source": interpretation.source,
        "model": interpretation.model,
        "prompt_version": interpretation.prompt_version,
        "schema_version": interpretation.schema_version,
        "confidence": interpretation.confidence,
    }
    if not interpretation.in_scope:
        response = build_coach_refusal(
            explanation_source=interpretation.source,
            refusal_code=interpretation.refusal_code,
            ai_metadata=ai_metadata,
        )
    else:
        demo_session = await session.scalar(
            select(DemoSession)
            .where(DemoSession.user_id == user_id)
            .order_by(DemoSession.created_at.desc())
        )
        owned_card_codes = tuple(
            (demo_session.persona if demo_session else {}).get("owned_cards", [])
        )
        response = build_coach_plan(
            payload,
            hint_codes=interpretation.hint_codes,
            owned_card_codes=owned_card_codes,
            explanation_source=interpretation.source,
            ai_metadata=ai_metadata,
        )

    # 원문 질문은 저장하지 않는다. 대신 같은 입력 여부를 확인할 수 있는 해시와
    # 모델·프롬프트·스키마 버전, 허용된 의도만 남겨 실행 당시의 판단 경로를 재현한다.
    decision_id = uuid4()
    previous_hash = (
        await session.scalar(
            select(AuditEvent.event_hash)
            .where(
                AuditEvent.actor_id == str(user_id),
                AuditEvent.action == "COACH_INTENT_INTERPRETED",
            )
            .order_by(AuditEvent.created_at.desc())
            .limit(1)
        )
        or "0" * 64
    )
    audit_details = {
        "prompt_sha256": hashlib.sha256(payload.prompt.encode("utf-8")).hexdigest(),
        "source": interpretation.source,
        "model": interpretation.model,
        "prompt_version": interpretation.prompt_version,
        "schema_version": interpretation.schema_version,
        "intent": interpretation.intent,
        "hint_codes": list(interpretation.hint_codes),
        "in_scope": interpretation.in_scope,
        "refusal_code": interpretation.refusal_code,
        "confidence": interpretation.confidence,
    }
    event_hash = hashlib.sha256(
        json.dumps(
            {"previous_hash": previous_hash, **audit_details},
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()
    session.add(
        AuditEvent(
            actor_type="USER",
            actor_id=str(user_id),
            action="COACH_INTENT_INTERPRETED",
            target_type="COACH_DECISION",
            target_id=str(decision_id),
            request_id=request_id_of(request),
            previous_hash=previous_hash,
            event_hash=event_hash,
            deployment_version=settings.app_version,
            details=audit_details,
        )
    )
    await session.commit()
    return response


def _report_month_window(year_month: str) -> tuple[datetime, datetime]:
    """YYYY-MM을 한국 시간 기준 월 시작·다음 달 시작으로 변환한다."""

    try:
        local_start = datetime.strptime(year_month, "%Y-%m").replace(tzinfo=KOREA_TIMEZONE)
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail="날짜는 YYYY-MM 형식으로 입력해 주세요.",
        ) from exc
    if local_start.month == 12:
        local_end = local_start.replace(year=local_start.year + 1, month=1)
    else:
        local_end = local_start.replace(month=local_start.month + 1)
    return local_start.astimezone(UTC), local_end.astimezone(UTC)


async def _monthly_benefit_summary(
    session: AsyncSession,
    *,
    user_id: UUID,
    month_start: datetime,
    month_end: datetime,
) -> dict:
    """결제·계산 원장에서 월 지출과 혜택을 한 번만 합산한다."""

    rows = (
        await session.execute(
            select(BenefitCalculationRun, PaymentTransactionEvent)
            .join(
                PaymentTransactionEvent,
                PaymentTransactionEvent.id == BenefitCalculationRun.transaction_event_id,
            )
            .where(
                BenefitCalculationRun.user_id == user_id,
                PaymentTransactionEvent.event_type == "APPROVAL",
                PaymentTransactionEvent.occurred_at >= month_start,
                PaymentTransactionEvent.occurred_at < month_end,
            )
            .order_by(PaymentTransactionEvent.occurred_at)
        )
    ).all()
    category_totals: dict[str, dict[str, int | str]] = {}
    captured_benefit_krw = 0
    missed_benefit_krw = 0
    spend_krw = 0
    for run, transaction in rows:
        captured = max(0, int(transaction.actual_reward_krw or 0))
        missed = max(0, int(run.top_missed_benefit_krw or 0))
        _, category_label = normalize_merchant_category(
            transaction.merchant_category,
            transaction.merchant_name,
        )
        category = category_totals.setdefault(
            transaction.merchant_category,
            {
                "category": category_label,
                "captured_krw": 0,
                "missed_krw": 0,
            },
        )
        category["captured_krw"] = int(category["captured_krw"]) + captured
        category["missed_krw"] = int(category["missed_krw"]) + missed
        captured_benefit_krw += captured
        missed_benefit_krw += missed
        spend_krw += abs(int(transaction.amount_krw))

    potential_benefit_krw = captured_benefit_krw + missed_benefit_krw
    capture_rate = (
        round(captured_benefit_krw * 100 / potential_benefit_krw) if potential_benefit_krw else 0
    )
    category_rows = sorted(
        category_totals.values(),
        key=lambda row: int(row["captured_krw"]) + int(row["missed_krw"]),
        reverse=True,
    )[:6]
    return {
        "transaction_count": len(rows),
        "spend_krw": spend_krw,
        "captured_benefit_krw": captured_benefit_krw,
        "missed_benefit_krw": missed_benefit_krw,
        "potential_benefit_krw": potential_benefit_krw,
        "capture_rate": capture_rate,
        "category_rows": category_rows,
    }


@router.get("/user/reports/monthly/{year_month}")
async def monthly_report(
    year_month: str,
    user_id: UUID = Depends(current_user_id),
    session: AsyncSession = Depends(get_session),
) -> dict:
    month_start, month_end = _report_month_window(year_month)
    local_start = month_start.astimezone(KOREA_TIMEZONE)
    if local_start.month == 1:
        previous_local_start = local_start.replace(
            year=local_start.year - 1,
            month=12,
        )
    else:
        previous_local_start = local_start.replace(month=local_start.month - 1)
    previous_month_start = previous_local_start.astimezone(UTC)
    demo_session = await session.scalar(
        select(DemoSession)
        .where(DemoSession.user_id == user_id)
        .order_by(DemoSession.created_at.desc())
    )
    persona = demo_session.persona if demo_session else {}
    summary = await _monthly_benefit_summary(
        session,
        user_id=user_id,
        month_start=month_start,
        month_end=month_end,
    )
    previous_summary = await _monthly_benefit_summary(
        session,
        user_id=user_id,
        month_start=previous_month_start,
        month_end=month_start,
    )
    capture_rate = int(summary["capture_rate"])
    previous_month_capture_rate = int(previous_summary["capture_rate"])
    cohorts = build_benefit_cohorts(
        str(persona.get("age_band", "20대")),
        capture_rate,
        int(summary["spend_krw"]),
    )
    primary_cohort = next(item for item in cohorts if item["available"])
    capture_rate_change = abs(capture_rate - previous_month_capture_rate)
    character_message = (
        f"지난달보다 혜택을 {capture_rate_change}%p 더 잘 챙겼어요!"
        if capture_rate >= previous_month_capture_rate
        else f"지난달보다 혜택을 {capture_rate_change}%p 덜 챙겼어요. 다음 결제부터 함께 확인해요!"
    )
    return {
        "year_month": year_month,
        "transaction_count": summary["transaction_count"],
        "spend_krw": summary["spend_krw"],
        "captured_benefit_krw": summary["captured_benefit_krw"],
        "missed_benefit_krw": summary["missed_benefit_krw"],
        "potential_benefit_krw": summary["potential_benefit_krw"],
        "capture_rate": capture_rate,
        "previous_month_capture_rate": previous_month_capture_rate,
        "cohort": {
            "label": primary_cohort["label"],
            "percentile": primary_cohort["percentile"],
            "message": primary_cohort["message"],
        },
        "cohorts": cohorts,
        "cohort_metric": "BENEFIT_CAPTURE_RATE",
        "cohort_notice": ("공식 소비 통계를 참고해 비슷한 소비 그룹에서의 예상 위치를 보여드려요."),
        "cohort_sources": list(PUBLIC_SOURCE_LEDGER),
        "character": {
            "name": "스타프렌즈 코치",
            "mood": "PROUD" if capture_rate >= 60 else "ENCOURAGING",
            "message": character_message,
            "unlocked_item": "옐로 러닝 재킷",
        },
        "category_rows": summary["category_rows"],
        "privacy": "내 정보는 다른 사람에게 보이지 않아요.",
    }


# ---------------------------------------------------------------------------
# 카드 탐색과 고객 행동 이벤트
# ---------------------------------------------------------------------------
@router.get("/user/cards")
async def cards(user_id: UUID = Depends(current_user_id)) -> dict:
    _ = user_id
    return {
        "items": [product.public_view() for product in get_product_catalog().products],
    }


@router.get("/user/cards/{card_code}")
async def card_detail(
    card_code: str,
    user_id: UUID = Depends(current_user_id),
    session: AsyncSession = Depends(get_session),
) -> dict:
    product = get_product_catalog().by_code.get(card_code)
    if product is None:
        raise HTTPException(status_code=404, detail="카드 상품을 찾을 수 없습니다.")
    card = get_catalog().by_code.get(card_code)
    if card is None:
        return {
            **product.public_view(),
            "rules": [],
            "application_url": product.application_url,
            "annual_projection": None,
            "break_even": None,
            "application_bridge": {
                "title": "상품 혜택을 더 확인해 보세요",
                "body": "세부 이용 조건과 연회비는 KB국민카드 상품 안내에서 확인할 수 있어요.",
                "cta_label": "상품 혜택 확인",
            },
        }

    recent = (
        await session.execute(
            select(BenefitCalculationEntry, PaymentTransactionEvent)
            .join(
                BenefitCalculationRun,
                BenefitCalculationRun.id == BenefitCalculationEntry.run_id,
            )
            .join(
                PaymentTransactionEvent,
                PaymentTransactionEvent.id == BenefitCalculationRun.transaction_event_id,
            )
            .where(
                BenefitCalculationRun.user_id == user_id,
                BenefitCalculationEntry.card_code == card_code,
                BenefitCalculationEntry.expected_benefit_krw > 0,
            )
            .order_by(BenefitCalculationRun.created_at.desc())
            .limit(1)
        )
    ).first()
    annual_projection = None
    break_even = None
    if recent is not None:
        entry, transaction = recent
        estimated_benefit = entry.annual_net_benefit_krw + card.annual_fee_krw
        annual_projection = {
            "estimated_benefit_krw": estimated_benefit,
            "annual_fee_krw": card.annual_fee_krw,
            "net_benefit_krw": entry.annual_net_benefit_krw,
            "basis": "최근 결제와 같은 소비가 이어질 때 받을 수 있는 혜택이에요.",
        }
        if card.annual_fee_krw == 0:
            break_even = {
                "monthly_spend_krw": 0,
                "months_to_fee_recovery": 0,
                "message": "연회비 부담 없이 혜택을 받을 수 있어요.",
            }
        else:
            monthly_benefit = max(1, estimated_benefit // 12)
            # 표시용 손익분기점도 원 단위 정수로만 계산한다. 연회비를 최근 거래의
            # 혜택률로 나눈 뒤 월평균으로 환산하고, 사용자가 이해하기 쉬운 천원
            # 단위로 올림한다.
            break_even_numerator = card.annual_fee_krw * abs(transaction.amount_krw)
            break_even_denominator = max(1, entry.expected_benefit_krw) * 12
            raw_monthly_spend = (
                break_even_numerator + break_even_denominator - 1
            ) // break_even_denominator
            monthly_spend = (raw_monthly_spend + 999) // 1_000 * 1_000
            break_even = {
                "monthly_spend_krw": monthly_spend,
                "months_to_fee_recovery": (card.annual_fee_krw + monthly_benefit - 1)
                // monthly_benefit,
                "message": (
                    f"비슷한 소비가 이어지면 월 {monthly_spend:,}원부터 "
                    "연회비보다 큰 혜택을 기대할 수 있어요."
                ),
            }
    return {
        **product.public_view(),
        **card.model_dump(mode="json"),
        "application_url": product.application_url,
        "calculation_ready": True,
        "annual_projection": annual_projection,
        "break_even": break_even,
        "application_bridge": {
            "title": "내 소비와 잘 맞는지 확인했어요",
            "body": (
                break_even["message"]
                if break_even is not None
                else "결제내역이 쌓이면 연회비를 포함한 혜택을 확인할 수 있어요."
            ),
            "cta_label": "발급하러 가기",
        },
    }


@router.post("/user/recommendation-events", status_code=202)
async def recommendation_events(
    payload: RecommendationEventIn,
    user_id: UUID = Depends(current_user_id),
    session: AsyncSession = Depends(get_session),
) -> dict:
    session.add(
        RecommendationEvent(
            user_id=user_id,
            replay_id=payload.replay_id,
            card_code=payload.card_code,
            event_type=payload.event_type,
            event_metadata=payload.metadata,
        )
    )
    await session.commit()
    return {"accepted": True}


# SSE는 계산 완료 알림의 연결 상태를 유지한다. 역방향 프록시 버퍼링을 끄고
# heartbeat를 보내 중간 네트워크 장비가 유휴 연결을 종료하지 않게 한다.
@router.get("/user/event-stream")
async def event_stream(user_id: UUID = Depends(current_user_id)) -> StreamingResponse:
    async def events():
        yield f"event: ready\ndata: {json.dumps({'user_id': str(user_id)})}\n\n"
        while True:
            await asyncio.sleep(15)
            yield f"event: heartbeat\ndata: {json.dumps({'at': datetime.now(UTC).isoformat()})}\n\n"

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# ---------------------------------------------------------------------------
# 운영자 전용 조회·공공데이터 작업 요청
#
# 사용자 토큰과 별개인 내부 키를 요구한다. 비밀값 자체는 응답이나 로그에 남기지
# 않으며, 동기화 요청은 Outbox로 넘겨 HTTP 요청이 외부 API 처리시간에 묶이지 않는다.
# ---------------------------------------------------------------------------
@router.get("/internal/reconciliation/today")
async def reconciliation_snapshot(
    x_internal_key: str | None = Header(default=None),
    session: AsyncSession = Depends(get_session),
) -> dict:
    if x_internal_key != get_settings().event_hmac_secret:
        raise HTTPException(status_code=401, detail="운영 인증키가 필요합니다.")
    received = await session.scalar(select(func.count()).select_from(PaymentTransactionEvent))
    calculated = await session.scalar(select(func.count()).select_from(BenefitCalculationRun))
    notified = await session.scalar(
        select(func.count()).select_from(OutboxMessage).where(OutboxMessage.status == "PUBLISHED")
    )
    difference = max(0, (received or 0) - (calculated or 0))
    return {
        "business_date": datetime.now(UTC).astimezone().date().isoformat(),
        "received_count": received or 0,
        "calculated_count": calculated or 0,
        "notified_count": notified or 0,
        "difference_count": difference,
        "status": "MATCHED" if difference == 0 else "REVIEW_REQUIRED",
    }


@router.post("/internal/public-data/merchant-sync", status_code=202)
async def request_public_merchant_sync(
    payload: PublicMerchantSyncRequest,
    x_internal_key: str | None = Header(default=None),
    session: AsyncSession = Depends(get_session),
) -> dict:
    if x_internal_key != get_settings().event_hmac_secret:
        raise HTTPException(status_code=401, detail="운영 인증키가 필요합니다.")
    if not get_settings().komsco_sync_enabled:
        raise HTTPException(
            status_code=409,
            detail="KOMSCO_SYNC_ENABLED가 비활성화되어 있습니다.",
        )
    message = OutboxMessage(
        aggregate_type="public_data_sync",
        aggregate_id=str(uuid4()),
        event_type="KOMSCO_MERCHANT_SYNC_REQUESTED",
        payload=payload.model_dump(mode="json"),
    )
    session.add(message)
    await session.commit()
    return {
        "accepted": True,
        "job_id": message.id,
        "scope_count": len(payload.emd_codes),
        "source": "KOMSCO_CARD_FRANCHISES_V3",
    }


@router.get("/internal/public-data/merchant-sync/status")
async def public_merchant_sync_status(
    x_internal_key: str | None = Header(default=None),
    session: AsyncSession = Depends(get_session),
) -> dict:
    if x_internal_key != get_settings().event_hmac_secret:
        raise HTTPException(status_code=401, detail="운영 인증키가 필요합니다.")
    runs = (
        await session.scalars(
            select(PublicMerchantSyncRun)
            .order_by(PublicMerchantSyncRun.started_at.desc())
            .limit(20)
        )
    ).all()
    return {
        "items": [
            {
                "id": run.id,
                "provider_code": run.provider_code,
                "criterion_date": run.criterion_date,
                "emd_code": run.emd_code,
                "state": run.state,
                "requested_pages": run.requested_pages,
                "received_rows": run.received_rows,
                "inserted_rows": run.inserted_rows,
                "updated_rows": run.updated_rows,
                "rejected_rows": run.rejected_rows,
                "response_total_count": run.response_total_count,
                "response_hash": run.response_hash,
                "started_at": run.started_at,
                "completed_at": run.completed_at,
                "error_code": run.error_code,
            }
            for run in runs
        ],
        "service_key_configured": bool(get_settings().komsco_service_key.get_secret_value()),
    }
