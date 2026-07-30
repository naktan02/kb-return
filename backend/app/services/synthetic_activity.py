"""네 가지 합성 고객의 생활 패턴에 따라 지속적인 결제 이벤트를 만든다.

활동 후보·금액·카드·가맹점은 검수된 시나리오 안에서만 선택한다. AI는 후보 순서를
정할 수 있지만 원장에 없는 소비를 만들어낼 수 없으며, 생성 이벤트는
``SYNTHETIC_ACTIVITY_BOT`` 출처로 명확히 구분한다.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

import structlog
from sqlalchemy import func, select

from app.core.config import Settings, get_settings
from app.domain.catalog import get_catalog
from app.domain.comparison_catalog import get_comparison_catalog
from app.domain.types import EventType, PaymentEventIn
from app.infrastructure.db import SessionLocal
from app.infrastructure.models import AuditEvent, DemoSession, PaymentTransactionEvent
from app.services.calculations import ingest_and_calculate, payload_digest
from app.services.cardpicker_merchants import nearby_cardpicker_places
from app.services.llm_gateway import choose_synthetic_activity

logger = structlog.get_logger()
SYNTHETIC_SOURCE_SYSTEM = "SYNTHETIC_ACTIVITY_BOT"


@dataclass(frozen=True)
class CardInstrument:
    """합성 결제에 사용할 검수된 카드 식별정보."""

    issuer_code: str
    product_code: str
    label: str
    payment_method: str
    is_kb: bool


@dataclass(frozen=True)
class ActivityTemplate:
    """가맹점·업종·금액·결제수단이 확정된 소비 활동 후보."""

    merchant_name: str
    category: str
    mcc: str
    amounts_krw: tuple[int, ...]
    kb_reward_bps: int
    other_reward_bps: int


@dataclass(frozen=True)
class SyntheticScenario:
    """한 합성 고객의 공개 프로필과 선택 가능한 생활 패턴."""

    code: str
    display_name: str
    scenario_name: str
    age_band: str
    gender: str
    job: str
    preferences: tuple[str, ...]
    lifestyle_summary: str
    benefit_capture_rate: int
    cohort_percentile: int
    previous_month_spend_krw: int
    home_lat: float
    home_lng: float
    instruments: tuple[CardInstrument, ...]
    activities: tuple[ActivityTemplate, ...]

    @property
    def owned_cards(self) -> list[str]:
        return [instrument.product_code for instrument in self.instruments if instrument.is_kb]

    def persona(self) -> dict:
        return {
            "scenario_code": self.code,
            "scenario_name": self.scenario_name,
            "age_band": self.age_band,
            "gender": self.gender,
            "job": self.job,
            "preferences": list(self.preferences),
            "lifestyle_summary": self.lifestyle_summary,
            "benefit_capture_rate": self.benefit_capture_rate,
            "cohort_percentile": self.cohort_percentile,
            "previous_month_spend_krw": self.previous_month_spend_krw,
            "home_location": {"lat": self.home_lat, "lng": self.home_lng},
            "owned_cards": self.owned_cards,
            "payment_portfolio": [
                {
                    "issuer_code": instrument.issuer_code,
                    "product_code": instrument.product_code,
                    "label": instrument.label,
                    "is_kb": instrument.is_kb,
                }
                for instrument in self.instruments
            ],
            "synthetic": True,
            "synthetic_activity_enabled": True,
        }


def comparison_instrument(code: str) -> CardInstrument:
    """타사 비교 카탈로그에서 공개 허용된 표시정보만 가져온다."""

    product = get_comparison_catalog().by_code[code]
    return CardInstrument(
        issuer_code=product.issuer_code,
        product_code=product.code,
        label=product.product_name,
        payment_method="OTHER_CARD",
        is_kb=False,
    )


def kb_instrument(code: str, label: str, payment_method: str = "KB_CARD") -> CardInstrument:
    """보유 KB카드를 합성 결제수단으로 표현한다."""

    return CardInstrument(
        issuer_code="KB_CARD",
        product_code=code,
        label=label,
        payment_method=payment_method,
        is_kb=True,
    )


SCENARIOS: dict[str, SyntheticScenario] = {
    "young_professional": SyntheticScenario(
        code="young_professional",
        display_name="김민지",
        scenario_name="취향 소비형 직장인",
        age_band="20대",
        gender="여성",
        job="서비스 기획자",
        preferences=("카페", "온라인쇼핑", "공연", "구독"),
        lifestyle_summary="출퇴근 중 카페와 간편결제, 주말 문화생활이 잦아요.",
        benefit_capture_rate=68,
        cohort_percentile=17,
        previous_month_spend_krw=450_000,
        home_lat=37.49812,
        home_lng=127.02761,
        instruments=(
            comparison_instrument("SHINHAN_DEEP"),
            kb_instrument("KB-NORI2-KBPAY", "노리2 체크카드(KB Pay)", "KB_PAY"),
            comparison_instrument("SAMSUNG_TAPTAP"),
            kb_instrument("KB-MY-WISH", "My WE:SH 카드", "KB_PAY"),
        ),
        activities=(
            ActivityTemplate("스타벅스 강남R점", "cafe", "5814", (20_000, 12_800), 1000, 0),
            ActivityTemplate("쿠팡", "online_shopping", "5964", (83_900, 47_600), 200, 50),
            ActivityTemplate("서울교통공사", "transit", "4111", (52_000, 18_500), 1000, 0),
            ActivityTemplate("GS25 역삼점", "convenience", "5411", (8_700, 13_400), 500, 0),
            ActivityTemplate("배달의민족", "delivery", "5812", (31_500, 24_800), 500, 0),
            ActivityTemplate("넷플릭스", "subscription", "4899", (17_000,), 1000, 0),
            ActivityTemplate("올리브영 강남타운점", "beauty", "5977", (34_800, 21_500), 500, 0),
            ActivityTemplate("메가박스 코엑스", "culture", "7832", (28_000, 42_000), 500, 0),
            ActivityTemplate("무신사 스토어", "shopping", "5699", (69_000, 118_000), 500, 0),
            ActivityTemplate("파리바게뜨 역삼점", "bakery", "5462", (18_600, 11_200), 500, 0),
        ),
    ),
    "family_manager": SyntheticScenario(
        code="family_manager",
        display_name="박준호",
        scenario_name="가족 생활비 관리자",
        age_band="40대",
        gender="남성",
        job="제조업 팀장",
        preferences=("마트", "교육", "주유", "외식"),
        lifestyle_summary="가족 장보기와 자녀 교육비, 주말 외식 비중이 높아요.",
        benefit_capture_rate=54,
        cohort_percentile=38,
        previous_month_spend_krw=1_180_000,
        home_lat=37.5208718,
        home_lng=126.9279072,
        instruments=(
            comparison_instrument("SHINHAN_MRLIFE"),
            kb_instrument("KB-WISH-TOGETHER", "WE:SH Together 카드"),
            comparison_instrument("SAMSUNG_ID_ON"),
            kb_instrument("KB-GOODDAY", "굿데이카드"),
        ),
        activities=(
            ActivityTemplate("이마트 마포점", "grocery", "5411", (128_300, 76_400), 1000, 100),
            ActivityTemplate("SK에너지 여의도점", "gas", "5541", (70_000, 91_000), 1000, 50),
            ActivityTemplate("메가스터디", "education", "8299", (150_000, 230_000), 500, 0),
            ActivityTemplate("아웃백 여의도점", "food", "5812", (86_000, 112_000), 1000, 100),
            ActivityTemplate("CU 공덕역점", "convenience", "5411", (16_200, 9_800), 500, 0),
            ActivityTemplate("KT 통신요금", "telecom", "4814", (89_000,), 1000, 0),
            ActivityTemplate("교보문고 여의도점", "education", "5942", (47_000, 82_000), 500, 0),
            ActivityTemplate("세브란스 건강검진센터", "healthcare", "8099", (186_000,), 500, 0),
            ActivityTemplate("롯데백화점 영등포점", "shopping", "5311", (142_000, 267_000), 500, 0),
            ActivityTemplate("파리크라상 여의도점", "bakery", "5462", (27_500, 18_900), 500, 0),
        ),
    ),
    "global_nomad": SyntheticScenario(
        code="global_nomad",
        display_name="이유진",
        scenario_name="글로벌 노마드",
        age_band="30대",
        gender="여성",
        job="소프트웨어 엔지니어",
        preferences=("해외여행", "교통", "구독", "디지털"),
        lifestyle_summary="출장과 여행이 잦고 글로벌 구독 서비스를 꾸준히 이용해요.",
        benefit_capture_rate=72,
        cohort_percentile=11,
        previous_month_spend_krw=860_000,
        home_lat=37.521574,
        home_lng=126.924258,
        instruments=(
            comparison_instrument("SAMSUNG_ID_GLOBAL"),
            kb_instrument("KB-WISH-TRAVEL", "WE:SH Travel 카드"),
            comparison_instrument("SHINHAN_PLY"),
            kb_instrument("KB-TRAVELERS-SPECIAL", "트래블러스 체크카드"),
        ),
        activities=(
            ActivityTemplate(
                "Airbnb Tokyo", "accommodation", "7011", (384_000, 246_000), 1000, 100
            ),
            ActivityTemplate("AREX 공항철도", "transit", "4111", (17_000, 32_000), 500, 0),
            ActivityTemplate("Spotify", "subscription", "4899", (10_900,), 1000, 0),
            ActivityTemplate("Apple App Store", "app_store", "5818", (29_000, 7_500), 1000, 0),
            ActivityTemplate("Blue Bottle Shibuya", "overseas", "5814", (18_600, 24_300), 350, 100),
            ActivityTemplate("대한항공", "travel", "4511", (642_000,), 1000, 100),
            ActivityTemplate("롯데면세점", "shopping", "5309", (238_000, 418_000), 500, 100),
            ActivityTemplate("Google One", "subscription", "4899", (11_900,), 1000, 0),
            ActivityTemplate("인천공항 리무진", "transit", "4131", (17_000, 34_000), 500, 0),
            ActivityTemplate("카페 레이어드 더현대", "cafe", "5814", (24_000, 16_500), 1000, 0),
        ),
    ),
    "active_local": SyntheticScenario(
        code="active_local",
        display_name="최영수",
        scenario_name="동네 생활형 자영업자",
        age_band="50대",
        gender="남성",
        job="카페 운영",
        preferences=("동네상권", "건강", "외식", "주유"),
        lifestyle_summary="생활권 안의 병원과 식당, 시장을 자주 이용하고 차량 이동이 많아요.",
        benefit_capture_rate=61,
        cohort_percentile=29,
        previous_month_spend_krw=730_000,
        home_lat=37.556675,
        home_lng=126.923794,
        instruments=(
            comparison_instrument("SHINHAN_DEEP_OIL"),
            kb_instrument("KB-OUR-NEIGHBORHOOD", "우리동네 체크카드"),
            comparison_instrument("SAMSUNG_ID_ALL"),
            kb_instrument("KB-GOODDAY", "굿데이카드"),
        ),
        activities=(
            ActivityTemplate("연세우리내과", "healthcare", "8011", (56_000, 34_500), 300, 0),
            ActivityTemplate("망원시장 정육점", "local", "5422", (48_700, 72_000), 300, 0),
            ActivityTemplate("한강식당", "food", "5812", (64_000, 38_000), 1000, 100),
            ActivityTemplate("GS칼텍스 합정점", "gas", "5541", (80_000, 65_000), 1000, 50),
            ActivityTemplate("올리브약국", "healthcare", "5912", (23_600, 41_200), 300, 0),
            ActivityTemplate("동네카페 온", "cafe", "5814", (14_500, 9_500), 500, 0),
            ActivityTemplate("망원동 주민센터 주차장", "parking", "7523", (6_000,), 300, 0),
            ActivityTemplate("홈플러스 합정점", "grocery", "5411", (96_000, 143_000), 500, 0),
            ActivityTemplate("메세나폴리스 약국", "healthcare", "5912", (18_400, 37_000), 300, 0),
            ActivityTemplate("월드컵시장 반찬가게", "local", "5499", (32_000, 46_000), 300, 0),
        ),
    ),
}

MERCHANT_ACTIVITY_DEFAULTS: dict[str, tuple[str, tuple[int, ...]]] = {
    "cafe": ("5814", (12_800, 19_500)),
    "convenience": ("5411", (8_900, 16_400)),
    "food": ("5812", (38_000, 67_000)),
    "grocery": ("5411", (72_000, 118_000)),
    "shopping": ("5699", (64_000, 129_000)),
    "healthcare": ("5912", (28_000, 54_000)),
    "bakery": ("5462", (13_500, 22_000)),
    "beauty": ("5977", (32_000, 58_000)),
    "gas": ("5541", (65_000, 80_000)),
    "education": ("8299", (92_000, 160_000)),
    "culture": ("7832", (24_000, 38_000)),
    "leisure": ("7999", (45_000, 78_000)),
    "parking": ("7523", (6_000, 12_000)),
    "local": ("5999", (31_000, 49_000)),
}


def _merchant_activity(place: dict) -> ActivityTemplate | None:
    """원장 가맹점을 합성 결제의 허용된 활동 후보로 바꾼다."""

    category = str(place.get("merchant_category") or "local")
    default = MERCHANT_ACTIVITY_DEFAULTS.get(category)
    merchant_name = str(place.get("name") or "").strip()
    if default is None or not merchant_name:
        return None
    mcc, amounts = default
    return ActivityTemplate(
        merchant_name=merchant_name,
        category=category,
        mcc=mcc,
        amounts_krw=amounts,
        kb_reward_bps=500,
        other_reward_bps=0,
    )


def get_scenario(code: str | None) -> SyntheticScenario:
    """알 수 없는 코드는 기본 직장인 시나리오로 안전하게 정규화한다."""

    return SCENARIOS.get(code or "", SCENARIOS["young_professional"])


def public_scenarios() -> list[dict]:
    """로그인 화면에 필요한 정보만 내보내고 내부 활동 후보는 숨긴다."""

    return [
        {
            "code": scenario.code,
            "name": scenario.scenario_name,
            "display_name": scenario.display_name,
            "age_band": scenario.age_band,
            "gender": scenario.gender,
            "job": scenario.job,
            "preferences": list(scenario.preferences),
            "lifestyle_summary": scenario.lifestyle_summary,
        }
        for scenario in SCENARIOS.values()
    ]


def build_synthetic_event(
    scenario: SyntheticScenario,
    *,
    session_id: UUID,
    user_id: UUID,
    sequence: int,
    occurred_at: datetime,
    activity_index: int | None = None,
    activity_override: ActivityTemplate | None = None,
    instrument_index: int | None = None,
) -> PaymentEventIn:
    """선택된 활동을 실제 수신 API와 동일한 결제 이벤트 계약으로 만든다.

    source_event_id와 approval_id에 시나리오·순번을 넣어 같은 주기의 재시도가
    별도 결제로 불어나지 않게 한다.
    """

    selected_index = (
        sequence % len(scenario.activities) if activity_index is None else activity_index
    )
    if activity_override is None and (
        selected_index < 0 or selected_index >= len(scenario.activities)
    ):
        raise ValueError("activity_index is outside the approved scenario activity set")
    activity = activity_override or scenario.activities[selected_index]
    selected_instrument_index = (
        sequence % len(scenario.instruments)
        if instrument_index is None
        else instrument_index
    )
    if selected_instrument_index < 0 or selected_instrument_index >= len(scenario.instruments):
        raise ValueError("instrument_index is outside the approved scenario instrument set")
    instrument = scenario.instruments[selected_instrument_index]
    amount_index = (sequence // len(scenario.activities)) % len(activity.amounts_krw)
    amount_krw = activity.amounts_krw[amount_index]
    reward_bps = activity.kb_reward_bps if instrument.is_kb else activity.other_reward_bps
    actual_reward_krw = amount_krw * reward_bps // 10_000
    event_key = f"{session_id}-{sequence:06d}"
    return PaymentEventIn(
        source_system=SYNTHETIC_SOURCE_SYSTEM,
        source_event_id=f"SYNTH-{event_key}",
        event_type=EventType.APPROVAL,
        user_id=user_id,
        approval_id=f"SYNTH-A-{event_key}",
        occurred_at=occurred_at,
        posted_at=occurred_at + timedelta(seconds=2),
        merchant_name=activity.merchant_name,
        merchant_category=activity.category,
        mcc=activity.mcc,
        amount_krw=amount_krw,
        actual_reward_krw=actual_reward_krw,
        payment_method=instrument.payment_method,
        issuer_code=instrument.issuer_code,
        card_product_code=instrument.product_code,
    )


async def generate_synthetic_activity_once(
    settings: Settings | None = None,
    *,
    now: datetime | None = None,
) -> int:
    """활성 합성 세션별로 필요한 다음 결제를 최대 한 건 생성한다."""

    active_settings = settings or get_settings()
    if not active_settings.synthetic_activity_enabled:
        return 0
    current_time = now or datetime.now(UTC)
    generated = 0
    async with SessionLocal() as session:
        sessions = (
            await session.scalars(
                select(DemoSession)
                .where(DemoSession.expires_at > current_time)
                .order_by(DemoSession.created_at.desc())
                .limit(active_settings.synthetic_activity_max_sessions)
            )
        ).all()
        for demo_session in sessions:
            last_created_at = await session.scalar(
                select(func.max(PaymentTransactionEvent.created_at)).where(
                    PaymentTransactionEvent.user_id == demo_session.user_id,
                    PaymentTransactionEvent.source_system == SYNTHETIC_SOURCE_SYSTEM,
                )
            )
            if last_created_at is not None and last_created_at.tzinfo is None:
                last_created_at = last_created_at.replace(tzinfo=UTC)
            if last_created_at is not None and current_time - last_created_at < timedelta(
                seconds=active_settings.synthetic_activity_interval_seconds
            ):
                continue
            sequence = int(
                await session.scalar(
                    select(func.count())
                    .select_from(PaymentTransactionEvent)
                    .where(
                        PaymentTransactionEvent.user_id == demo_session.user_id,
                        PaymentTransactionEvent.source_system == SYNTHETIC_SOURCE_SYSTEM,
                    )
                )
                or 0
            )
            scenario = get_scenario(demo_session.persona.get("scenario_code"))
            cardpicker_places = await nearby_cardpicker_places(
                active_settings,
                lat=scenario.home_lat,
                lng=scenario.home_lng,
                radius_m=5_000,
            )
            dynamic_activities = [
                activity
                for activity in (
                    _merchant_activity(place) for place in cardpicker_places[:24]
                )
                if activity is not None
            ]
            activity_candidates = [*scenario.activities, *dynamic_activities]
            # AI가 반환하는 것은 activities 안의 인덱스뿐이다. 아래에서 다시 배열을
            # 조회하므로 모델이 임의 금액이나 카드명을 넣어도 원장에 반영되지 않는다.
            decision = await choose_synthetic_activity(
                active_settings,
                persona={
                    "scenario_code": scenario.code,
                    "age_band": scenario.age_band,
                    "gender": scenario.gender,
                    "job": scenario.job,
                    "preferences": list(scenario.preferences),
                    "lifestyle_summary": scenario.lifestyle_summary,
                },
                activities=[
                    {
                        "activity_index": index,
                        "merchant_name": activity.merchant_name,
                        "category": activity.category,
                    }
                    for index, activity in enumerate(activity_candidates)
                ],
                sequence=sequence,
                hour_kst=current_time.astimezone(ZoneInfo("Asia/Seoul")).hour,
            )
            event = build_synthetic_event(
                scenario,
                session_id=demo_session.id,
                user_id=demo_session.user_id,
                sequence=sequence,
                occurred_at=current_time,
                activity_index=(
                    decision.activity_index
                    if decision.activity_index < len(scenario.activities)
                    else None
                ),
                activity_override=(
                    activity_candidates[decision.activity_index]
                    if decision.activity_index >= len(scenario.activities)
                    else None
                ),
            )
            _, run, _, duplicated = await ingest_and_calculate(
                session,
                event,
                idempotency_key=f"synthetic:{demo_session.id}:{sequence}",
                catalog=get_catalog(),
                request_id=f"synthetic-bot:{event.source_event_id}",
                previous_month_spend_krw=scenario.previous_month_spend_krw,
            )
            decision_details = {
                "scenario_code": scenario.code,
                "activity_index": decision.activity_index,
                "decision_source": decision.source,
                "confidence": decision.confidence,
                "rationale_code": decision.rationale_code,
                "model": decision.model,
                "prompt_version": decision.prompt_version,
                "schema_version": decision.schema_version,
                "merchant_reference": (
                    "CARDPICKER_MERCHANT_LEDGER"
                    if decision.activity_index >= len(scenario.activities)
                    else "CURATED_ACTIVITY"
                ),
                "source_event_id": event.source_event_id,
                "duplicated": duplicated,
            }
            previous_hash = "0" * 64
            session.add(
                AuditEvent(
                    actor_type="SYSTEM",
                    actor_id="SYNTHETIC_AI_BOT",
                    action="SYNTHETIC_ACTIVITY_SELECTED",
                    target_type="BENEFIT_CALCULATION_RUN",
                    target_id=str(run.id),
                    request_id=f"synthetic-bot:{event.source_event_id}",
                    previous_hash=previous_hash,
                    event_hash=payload_digest({"previous_hash": previous_hash, **decision_details}),
                    deployment_version=active_settings.app_version,
                    details=decision_details,
                )
            )
            await session.commit()
            generated += 1
    if generated:
        logger.info("synthetic_activity_generated", session_count=generated)
    return generated
