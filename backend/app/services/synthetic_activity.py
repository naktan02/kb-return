"""네 가지 합성 고객의 월간 생활 패턴을 결제 이벤트로 만든다.

각 프로필은 매월 1일부터 말일까지 하루 한 건의 대표 소비 일정을 가진다. 현재
월에는 한국 시간의 현재 시각까지 도래한 일정만 원장에 반영한다. 날짜로 고정한
업무키를 사용하므로 워커 재시작이나 반복 실행이 거래·혜택을 불리지 않는다.
"""

from __future__ import annotations

import hashlib
from calendar import monthrange
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

import structlog
from sqlalchemy import select, text

from app.core.config import Settings, get_settings
from app.domain.catalog import get_catalog
from app.domain.comparison_catalog import get_comparison_catalog
from app.domain.types import EventType, PaymentEventIn
from app.infrastructure.db import SessionLocal
from app.infrastructure.models import AuditEvent, DemoSession, PaymentTransactionEvent
from app.services.calculations import ingest_and_calculate, payload_digest
from app.services.cardpicker_merchants import nearby_cardpicker_places

logger = structlog.get_logger()
SYNTHETIC_SOURCE_SYSTEM = "SYNTHETIC_ACTIVITY_BOT"
SYNTHETIC_DATASET_VERSION = "2026-08-01.1"
KOREA_TIMEZONE = ZoneInfo("Asia/Seoul")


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
            "synthetic_dataset_version": SYNTHETIC_DATASET_VERSION,
            "synthetic_bootstrap_complete": False,
        }


@dataclass(frozen=True)
class MonthlyActivityPattern:
    """프로필별 평일·주말 소비 순서와 정기 결제일을 정의한다."""

    weekday_activity_indices: tuple[int, ...]
    weekend_activity_indices: tuple[int, ...]
    weekday_times: tuple[tuple[int, int], ...]
    weekend_times: tuple[tuple[int, int], ...]
    recurring_activities: tuple[tuple[int, int], ...]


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
        display_name="국민",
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
            kb_instrument("KB-KPASS-CHECK", "K-패스 체크카드"),
            kb_instrument("KB-NORI2-PLAY", "노리2 체크카드(Play)"),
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
            kb_instrument("KB-EASY-ON", "Easy on카드"),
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
            kb_instrument("KB-NEED-GLOBAL", "NEED Global 카드"),
            kb_instrument("KB-SKYPASS-PLATINUM", "스카이패스 KB국민 플래티늄카드"),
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
            kb_instrument("KB-BIZ-PRIME", "Biz Prime 카드"),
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

# 하루 한 건의 대표 소비가 같은 업종만 반복되지 않도록 프로필별 생활 리듬을
# 분리한다. recurring_activities는 (결제일, activity index)이며 통신·구독·교육,
# 여행처럼 매일 발생하지 않는 거래를 해당 날짜에만 배치한다.
MONTHLY_ACTIVITY_PATTERNS: dict[str, MonthlyActivityPattern] = {
    "young_professional": MonthlyActivityPattern(
        weekday_activity_indices=(0, 3, 9, 4, 0, 6, 2),
        weekend_activity_indices=(7, 8, 4, 1, 9),
        weekday_times=((8, 12), (12, 24), (18, 42), (20, 18)),
        weekend_times=((10, 48), (14, 26), (19, 34)),
        recurring_activities=((5, 5), (12, 1), (19, 7), (26, 8)),
    ),
    "family_manager": MonthlyActivityPattern(
        weekday_activity_indices=(4, 1, 9, 0, 6, 4, 1),
        weekend_activity_indices=(0, 3, 8, 9, 6),
        weekday_times=((7, 36), (12, 16), (18, 28), (20, 6)),
        weekend_times=((9, 42), (13, 18), (18, 12)),
        recurring_activities=((3, 5), (8, 2), (17, 7), (24, 2)),
    ),
    "global_nomad": MonthlyActivityPattern(
        weekday_activity_indices=(9, 1, 3, 7, 9, 8, 4),
        weekend_activity_indices=(4, 9, 6, 1, 3),
        weekday_times=((7, 18), (11, 54), (18, 8), (21, 12)),
        weekend_times=((8, 36), (13, 42), (20, 24)),
        recurring_activities=((2, 2), (7, 7), (14, 5), (15, 0)),
    ),
    "active_local": MonthlyActivityPattern(
        weekday_activity_indices=(1, 5, 6, 2, 9, 3, 1),
        weekend_activity_indices=(7, 2, 5, 9, 3),
        weekday_times=((6, 54), (11, 38), (16, 24), (19, 8)),
        weekend_times=((8, 18), (12, 46), (17, 32)),
        recurring_activities=((4, 3), (10, 0), (18, 4), (25, 8)),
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


def _stable_number(*parts: object) -> int:
    """프로세스가 바뀌어도 같은 입력에 같은 정수를 돌려준다."""

    source = "|".join(str(part) for part in parts).encode("utf-8")
    return int.from_bytes(hashlib.sha256(source).digest()[:8], "big")


def _round_to_hundred(value: int) -> int:
    """원 단위 계산 뒤 합성 결제 표시금액을 100원 단위로 반올림한다."""

    return max(1_000, ((value + 50) // 100) * 100)


def _monthly_target_krw(scenario: SyntheticScenario, year: int, month: int) -> int:
    """프로필 기준액에 작은 계절 변동만 더한 월 결제 상한을 만든다."""

    variation_percent = 96 + _stable_number(scenario.code, year, month, "target") % 9
    return _round_to_hundred(scenario.previous_month_spend_krw * variation_percent // 100)


def _monthly_plan_rows(
    scenario: SyntheticScenario,
    *,
    year: int,
    month: int,
) -> list[dict]:
    """해당 월 전체의 날짜·업종·시간·금액을 먼저 확정한다.

    현재 날짜까지만 잘라 내기 전에 월말 목표금액을 계산해야 시간이 흐르는 동안
    이미 생성한 거래 금액이 바뀌지 않는다.
    """

    pattern = MONTHLY_ACTIVITY_PATTERNS[scenario.code]
    recurring_by_day = dict(pattern.recurring_activities)
    rows: list[dict] = []
    for day in range(1, monthrange(year, month)[1] + 1):
        local_midnight = datetime(
            year,
            month,
            day,
            tzinfo=KOREA_TIMEZONE,
        )
        is_weekend = local_midnight.weekday() >= 5
        activity_pool = (
            pattern.weekend_activity_indices if is_weekend else pattern.weekday_activity_indices
        )
        time_pool = pattern.weekend_times if is_weekend else pattern.weekday_times
        activity_index = recurring_by_day.get(
            day,
            activity_pool[
                _stable_number(scenario.code, year, month, day, "activity") % len(activity_pool)
            ],
        )
        hour, minute = time_pool[
            _stable_number(scenario.code, year, month, day, "time") % len(time_pool)
        ]
        # 월초 자정 직후에도 로그인 화면 뒤의 리턴 홈이 비어 있지 않도록 첫날
        # 한 건은 월 시작 시각에 둔다. 이후 날짜는 프로필별 생활 시간대를 그대로
        # 사용하므로 하루 한 건·월 합계·고정 업무키라는 원장 성질은 유지된다.
        if day == 1:
            hour, minute = 0, 0
        activity = scenario.activities[activity_index]
        amount_index = _stable_number(scenario.code, year, month, day, "amount") % len(
            activity.amounts_krw
        )
        rows.append(
            {
                "day": day,
                "occurred_at": local_midnight.replace(hour=hour, minute=minute).astimezone(UTC),
                "activity_index": activity_index,
                "instrument_index": _stable_number(scenario.code, year, month, day, "instrument")
                % len(scenario.instruments),
                "raw_amount_krw": activity.amounts_krw[amount_index],
            }
        )

    # 프로필별 월 결제액을 먼저 고정한 뒤 각 거래의 상대적 크기에 따라 정수로
    # 배분한다. 마지막 보정도 한 행에만 적용해 합계가 목표액과 정확히 일치한다.
    raw_total = sum(int(row["raw_amount_krw"]) for row in rows)
    target = _monthly_target_krw(scenario, year, month)
    for row in rows:
        raw_amount = int(row["raw_amount_krw"])
        scaled = (raw_amount * target + raw_total * 50) // (raw_total * 100) * 100
        row["amount_krw"] = max(1_000, scaled)
    difference = target - sum(int(row["amount_krw"]) for row in rows)
    adjustment_row = max(rows, key=lambda row: int(row["amount_krw"]))
    adjustment_row["amount_krw"] = int(adjustment_row["amount_krw"]) + difference
    return rows


def build_monthly_synthetic_events(
    scenario: SyntheticScenario,
    *,
    session_id: UUID,
    user_id: UUID,
    year: int,
    month: int,
    through: datetime,
) -> list[PaymentEventIn]:
    """월간 일정 중 ``through`` 시각까지 도래한 결제만 반환한다."""

    if through.tzinfo is None:
        raise ValueError("through must be timezone-aware")
    events: list[PaymentEventIn] = []
    for row in _monthly_plan_rows(scenario, year=year, month=month):
        occurred_at = row["occurred_at"]
        if not isinstance(occurred_at, datetime) or occurred_at > through:
            continue
        day = int(row["day"])
        schedule_key = (
            f"{SYNTHETIC_DATASET_VERSION}-{session_id.hex}-{year:04d}{month:02d}{day:02d}-01"
        )
        events.append(
            build_synthetic_event(
                scenario,
                session_id=session_id,
                user_id=user_id,
                sequence=day - 1,
                occurred_at=occurred_at,
                activity_index=int(row["activity_index"]),
                instrument_index=int(row["instrument_index"]),
                event_key=schedule_key,
                amount_krw_override=int(row["amount_krw"]),
            )
        )
    return events


def synthetic_idempotency_key(event: PaymentEventIn) -> str:
    """수신 업무키와 같은 날짜 일정이 재처리돼도 한 건으로 수렴하게 한다."""

    return f"synthetic:{event.source_event_id}"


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
    event_key: str | None = None,
    amount_krw_override: int | None = None,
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
        sequence % len(scenario.instruments) if instrument_index is None else instrument_index
    )
    if selected_instrument_index < 0 or selected_instrument_index >= len(scenario.instruments):
        raise ValueError("instrument_index is outside the approved scenario instrument set")
    instrument = scenario.instruments[selected_instrument_index]
    amount_index = (sequence // len(scenario.activities)) % len(activity.amounts_krw)
    amount_krw = amount_krw_override or activity.amounts_krw[amount_index]
    reward_bps = activity.kb_reward_bps if instrument.is_kb else activity.other_reward_bps
    actual_reward_krw = amount_krw * reward_bps // 10_000
    resolved_event_key = event_key or f"{session_id}-{sequence:06d}"
    return PaymentEventIn(
        source_system=SYNTHETIC_SOURCE_SYSTEM,
        source_event_id=f"SYNTH-{resolved_event_key}",
        event_type=EventType.APPROVAL,
        user_id=user_id,
        approval_id=f"SYNTH-A-{resolved_event_key}",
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
    """활성 세션의 오늘 일정 중 아직 없는 결제만 원장에 반영한다."""

    active_settings = settings or get_settings()
    if not active_settings.synthetic_activity_enabled:
        return 0
    current_time = now or datetime.now(UTC)
    if current_time.tzinfo is None:
        current_time = current_time.replace(tzinfo=UTC)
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
            if demo_session.persona.get("synthetic_dataset_version") != SYNTHETIC_DATASET_VERSION:
                # 과거 버전의 반복 생성 세션은 만료될 때까지 조회만 허용한다.
                # 새 월간 일정과 섞으면 합계가 다시 부풀 수 있으므로 생성 대상에서 뺀다.
                continue
            if not demo_session.persona.get("synthetic_bootstrap_complete"):
                # 세션 생성 중에는 과거 월부터 순서대로 계산한다. 초기 계산이 끝나기
                # 전에 워커가 현재 월을 선점하지 않도록 준비 완료 이후에만 처리한다.
                continue
            scenario = get_scenario(demo_session.persona.get("scenario_code"))
            local_now = current_time.astimezone(KOREA_TIMEZONE)
            scheduled_events = build_monthly_synthetic_events(
                scenario,
                session_id=demo_session.id,
                user_id=demo_session.user_id,
                year=local_now.year,
                month=local_now.month,
                through=current_time,
            )
            if session.bind is not None and session.bind.dialect.name == "postgresql":
                await session.execute(
                    text("SELECT set_config('app.current_user_id', :user_id, true)"),
                    {"user_id": str(demo_session.user_id)},
                )
            existing_source_ids = set(
                (
                    await session.scalars(
                        select(PaymentTransactionEvent.source_event_id).where(
                            PaymentTransactionEvent.user_id == demo_session.user_id,
                            PaymentTransactionEvent.source_system == SYNTHETIC_SOURCE_SYSTEM,
                            PaymentTransactionEvent.source_event_id.in_(
                                [event.source_event_id for event in scheduled_events]
                            ),
                        )
                    )
                ).all()
            )
            missing_events = [
                event
                for event in scheduled_events
                if event.source_event_id not in existing_source_ids
            ]
            if not missing_events:
                continue

            # 오늘 새로 도래한 일정은 같은 업종의 CardPicker 가맹점이 있으면 실제
            # 가맹점 원장 이름을 사용한다. 날짜·업종·금액·카드는 일정 원장을 유지한다.
            cardpicker_places = await nearby_cardpicker_places(
                active_settings,
                lat=scenario.home_lat,
                lng=scenario.home_lng,
                radius_m=5_000,
            )
            activities_by_category: dict[str, list[ActivityTemplate]] = {}
            for place in cardpicker_places[:50]:
                activity = _merchant_activity(place)
                if activity is not None:
                    activities_by_category.setdefault(activity.category, []).append(activity)

            for event in missing_events:
                merchant_reference = "CURATED_ACTIVITY"
                dynamic_candidates = activities_by_category.get(event.merchant_category, [])
                if dynamic_candidates:
                    dynamic_activity = dynamic_candidates[
                        _stable_number(event.source_event_id, "merchant") % len(dynamic_candidates)
                    ]
                    event = event.model_copy(
                        update={
                            "merchant_name": dynamic_activity.merchant_name,
                            "mcc": dynamic_activity.mcc,
                        }
                    )
                    merchant_reference = "CARDPICKER_MERCHANT_LEDGER"

                _, run, _, duplicated = await ingest_and_calculate(
                    session,
                    event,
                    idempotency_key=synthetic_idempotency_key(event),
                    catalog=get_catalog(),
                    request_id=f"synthetic-schedule:{event.source_event_id}",
                    previous_month_spend_krw=scenario.previous_month_spend_krw,
                )
                schedule_details = {
                    "scenario_code": scenario.code,
                    "dataset_version": SYNTHETIC_DATASET_VERSION,
                    "scheduled_at": event.occurred_at.isoformat(),
                    "merchant_category": event.merchant_category,
                    "merchant_reference": merchant_reference,
                    "source_event_id": event.source_event_id,
                    "duplicated": duplicated,
                }
                previous_hash = "0" * 64
                session.add(
                    AuditEvent(
                        actor_type="SYSTEM",
                        actor_id="SYNTHETIC_SCHEDULE_BOT",
                        action="SYNTHETIC_ACTIVITY_MATERIALIZED",
                        target_type="BENEFIT_CALCULATION_RUN",
                        target_id=str(run.id),
                        request_id=f"synthetic-schedule:{event.source_event_id}",
                        previous_hash=previous_hash,
                        event_hash=payload_digest(
                            {"previous_hash": previous_hash, **schedule_details}
                        ),
                        deployment_version=active_settings.app_version,
                        details=schedule_details,
                    )
                )
                await session.commit()
                generated += int(not duplicated)
    if generated:
        logger.info(
            "synthetic_activity_materialized",
            event_count=generated,
            dataset_version=SYNTHETIC_DATASET_VERSION,
        )
    return generated
