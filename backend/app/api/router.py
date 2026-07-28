from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import current_user_id
from app.core.config import get_settings
from app.core.security import issue_access_token, verify_event_signature
from app.domain.catalog import get_catalog
from app.domain.types import (
    CoachPlanRequest,
    DemoSessionResponse,
    LoginRequest,
    PaymentEventIn,
    PublicMerchantSyncRequest,
    RecommendationEventIn,
)
from app.infrastructure.db import get_session
from app.infrastructure.models import (
    BenefitCalculationRun,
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
from app.services.coach import build_coach_plan
from app.services.demo import create_demo

router = APIRouter()


def request_id_of(request: Request) -> str:
    return str(getattr(request.state, "request_id", uuid4()))


@router.post("/demo/session", response_model=DemoSessionResponse, status_code=201)
async def demo_session(
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> DemoSessionResponse:
    if not get_settings().demo_mode:
        raise HTTPException(status_code=404, detail="데모 모드가 비활성화되어 있습니다.")
    created, first_replay_id = await create_demo(session, get_catalog(), request_id_of(request))
    token, expires_at = issue_access_token(created.user_id, created.id)
    return DemoSessionResponse(
        access_token=token,
        expires_at=expires_at,
        user={
            "id": str(created.user_id),
            "name": created.display_name,
            **created.persona,
        },
        first_replay_id=first_replay_id,
    )


@router.post("/auth/login", response_model=DemoSessionResponse)
async def login(
    payload: LoginRequest,
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> DemoSessionResponse:
    settings = get_settings()
    if (
        payload.login_id != settings.demo_login_id
        or payload.password != settings.demo_login_password.get_secret_value()
    ):
        raise HTTPException(status_code=401, detail="아이디 또는 비밀번호가 일치하지 않습니다.")
    created, first_replay_id = await create_demo(session, get_catalog(), request_id_of(request))
    token, expires_at = issue_access_token(created.user_id, created.id)
    return DemoSessionResponse(
        access_token=token,
        expires_at=expires_at,
        user={
            "id": str(created.user_id),
            "name": created.display_name,
            **created.persona,
        },
        first_replay_id=first_replay_id,
    )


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


@router.get("/user/replays")
async def replays(
    user_id: UUID = Depends(current_user_id),
    session: AsyncSession = Depends(get_session),
) -> dict:
    rows = await get_replay_rows(session, user_id)
    items = []
    for run, transaction in rows:
        items.append(
            {
                "id": run.id,
                "transaction_id": transaction.id,
                "occurred_at": transaction.occurred_at,
                "merchant_name": transaction.merchant_name,
                "merchant_category": transaction.merchant_category,
                "amount_krw": transaction.amount_krw,
                "actual_reward_krw": transaction.actual_reward_krw,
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
    return {
        "items": items,
        "summary": {
            "monthly_missed_benefit_krw": sum(item["missed_benefit_krw"] or 0 for item in items),
            "benefit_capture_rate": 68,
            "replay_count": len(items),
            "as_of": datetime.now(UTC),
        },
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
            "occurred_at": transaction.occurred_at,
            "merchant_name": transaction.merchant_name,
            "merchant_category": transaction.merchant_category,
            "amount_krw": transaction.amount_krw,
            "actual_reward_krw": transaction.actual_reward_krw,
            "issuer_code": transaction.issuer_code,
            "state": run.calculation_state,
        },
        "comparison_available": run.comparison_available,
        "policy_snapshot": run.policy_snapshot,
        "input_hash": run.input_hash,
        "output_hash": run.output_hash,
        "candidates": [candidate.model_dump(mode="json") for candidate in candidates[:10]],
        "calculation_notice": (
            "실제 수혜액과 거래시점에 유효한 KB국민카드 정책을 동일 기준으로 비교했습니다."
            if run.comparison_available
            else "실제 수혜액이 없어 놓친 혜택 비교를 제공하지 않습니다."
        ),
    }


@router.get("/user/navigator")
async def navigator(user_id: UUID = Depends(current_user_id)) -> dict:
    _ = user_id
    return {
        "as_of": datetime.now(UTC),
        "cards": [
            {
                "card_code": "KB-MY-WISH",
                "card_name": "My WE:SH 카드",
                "previous_month_spend_krw": 450000,
                "current_month_spend_krw": 382000,
                "next_tier_spend_krw": 400000,
                "remaining_to_tier_krw": 18000,
                "benefit_used_krw": 12800,
                "benefit_cap_krw": 20000,
                "benefit_remaining_krw": 7200,
                "capture_rate": 64,
                "accent": "#5B55E7",
                "meters": [
                    {"label": "KB Pay", "used_krw": 4200, "cap_krw": 5000},
                    {"label": "음식·편의", "used_krw": 3600, "cap_krw": 5000},
                    {"label": "배달·OTT", "used_krw": 5000, "cap_krw": 5000},
                ],
            },
            {
                "card_code": "KB-KPASS-CREDIT",
                "card_name": "K-패스카드",
                "previous_month_spend_krw": 330000,
                "current_month_spend_krw": 241000,
                "next_tier_spend_krw": 300000,
                "remaining_to_tier_krw": 59000,
                "benefit_used_krw": 6100,
                "benefit_cap_krw": 10000,
                "benefit_remaining_krw": 3900,
                "capture_rate": 61,
                "accent": "#3A78E0",
                "meters": [
                    {"label": "대중교통", "used_krw": 4200, "cap_krw": 5000},
                    {"label": "통신·커피", "used_krw": 1900, "cap_krw": 5000},
                ],
            },
        ],
        "guidance": {
            "title": "추가 소비 없이 18,000원만 결제수단을 바꿔보세요",
            "body": "예정된 장보기 결제를 My WE:SH로 하면 다음 실적 구간에 도달해요.",
            "additional_spend_krw": 0,
        },
    }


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
]


@router.get("/user/merchant-map/places")
async def merchant_places(
    user_id: UUID = Depends(current_user_id),
    session: AsyncSession = Depends(get_session),
) -> dict:
    _ = user_id
    public_rows = (
        await session.scalars(
            select(MerchantPlace)
            .where(
                MerchantPlace.active.is_(True),
                MerchantPlace.latitude.is_not(None),
                MerchantPlace.longitude.is_not(None),
            )
            .order_by(MerchantPlace.updated_at.desc())
            .limit(100)
        )
    ).all()
    public_items = [
        {
            "id": f"public-{row.id}",
            "name": row.display_name,
            "category": row.merchant_category or "지역 가맹점",
            "merchant_category": row.merchant_category or "local",
            "lat": float(row.latitude),
            "lng": float(row.longitude),
            "distance_m": None,
            "recommended_card": "우리동네 체크카드",
            "card_code": "KB-OUR-NEIGHBORHOOD",
            "estimated_benefit_krw": 750,
            "reason": "한국조폐공사 가맹점 원장과 KB 생활혜택 정책이 일치해요",
            "source": "KOMSCO_CARD_FRANCHISES_V3",
            "provenance": row.provenance[-1:] if row.provenance else [],
        }
        for row in public_rows
    ]
    return {
        "center": {"lat": 37.4998, "lng": 127.0272},
        "items": [*PLACES, *public_items],
        "public_data": {
            "source": "한국조폐공사 카드 가맹점 기본정보",
            "integrated_count": len(public_items),
            "notice": "좌표가 확인된 공공데이터 가맹점만 지도에 표시합니다.",
        },
    }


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


@router.post("/user/coach/plans")
async def coach_plan(
    payload: CoachPlanRequest,
    user_id: UUID = Depends(current_user_id),
) -> dict:
    _ = user_id
    return build_coach_plan(payload)


@router.get("/user/reports/monthly/{year_month}")
async def monthly_report(year_month: str, user_id: UUID = Depends(current_user_id)) -> dict:
    _ = user_id
    if len(year_month) != 7 or year_month[4] != "-":
        raise HTTPException(status_code=422, detail="기준월은 YYYY-MM 형식이어야 합니다.")
    return {
        "year_month": year_month,
        "captured_benefit_krw": 48700,
        "missed_benefit_krw": 22600,
        "potential_benefit_krw": 71300,
        "capture_rate": 68,
        "previous_month_capture_rate": 52,
        "cohort": {
            "label": "20대 남성 직장인",
            "sample_size": 1248,
            "percentile": 17,
            "message": "비슷한 생활패턴 고객 중 상위 17%예요.",
        },
        "character": {
            "name": "스타프렌즈 코치",
            "mood": "PROUD",
            "message": "지난달보다 혜택을 16%p 더 잘 챙겼어요!",
            "unlocked_item": "옐로 러닝 재킷",
        },
        "category_rows": [
            {"category": "교통", "captured_krw": 16400, "missed_krw": 1800},
            {"category": "카페", "captured_krw": 8300, "missed_krw": 6200},
            {"category": "쇼핑", "captured_krw": 15200, "missed_krw": 8800},
            {"category": "구독", "captured_krw": 8800, "missed_krw": 5800},
        ],
        "privacy": "표본 30명 이상인 비식별 집단 통계만 사용했습니다.",
    }


@router.get("/user/cards")
async def cards(user_id: UUID = Depends(current_user_id)) -> dict:
    _ = user_id
    catalog = get_catalog()
    return {
        "items": [
            {
                "code": card.code,
                "name": card.name,
                "card_type": card.card_type,
                "annual_fee_krw": card.annual_fee_krw,
                "description": card.description,
                "accent": card.accent,
                "tags": card.tags,
                "policy_version": card.policy_version,
                "source_url": card.source_url,
                "source_sha256": card.source_sha256,
                "recommendation_eligible": card.recommendation_eligible,
            }
            for card in catalog.cards
        ]
    }


@router.get("/user/cards/{card_code}")
async def card_detail(card_code: str, user_id: UUID = Depends(current_user_id)) -> dict:
    _ = user_id
    card = get_catalog().by_code.get(card_code)
    if card is None:
        raise HTTPException(status_code=404, detail="카드 상품을 찾을 수 없습니다.")
    return {
        **card.model_dump(mode="json"),
        "application_url": card.source_url,
        "annual_projection": {
            "estimated_benefit_krw": 186400 if card.card_type == "CREDIT" else 112800,
            "annual_fee_krw": card.annual_fee_krw,
            "net_benefit_krw": (
                186400 - card.annual_fee_krw if card.card_type == "CREDIT" else 112800
            ),
            "basis": "최근 3개월 합성 소비패턴의 12개월 환산값",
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
