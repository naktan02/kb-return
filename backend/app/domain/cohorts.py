"""공인 통계 기반 비교 그룹과 고객의 예상 혜택 위치를 계산한다.

실사용자 분포를 보유하지 않은 상태에서 가짜 회원 수를 만들지 않는다. 공개된
소비 규모·결제수단 통계를 기준 분포로 변환하고, 출처와 추정 방법을 응답에 함께
전달할 수 있도록 원장을 유지한다.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

ALGORITHM_VERSION = "public-benchmark-2026.07.29.3"
VERIFIED_OFFICIAL_OBSERVATION_COUNT = 10_825
BENCHMARK_METHOD = "OFFICIAL_AGGREGATE_POLICY_CALIBRATION"

PUBLIC_SOURCE_LEDGER = (
    {
        "id": "GYEONGGI_CARD_CONSUMPTION_20250806",
        "label": "경기도 카드 소비 데이터",
        "url": "https://www.data.go.kr/data/15128475/fileData.do",
        "use": "연령·업종별 카드 매출금액과 건수 비중",
        "checked_at": "2026-07-29",
        "published_row_count": VERIFIED_OFFICIAL_OBSERVATION_COUNT,
        "observation_unit": "집계행",
    },
    {
        "id": "INCHEON_FINANCIAL_STATISTICS_API",
        "label": "인천광역시 금융통계데이터",
        "url": "https://www.data.go.kr/data/15108981/openapi.do",
        "use": "연령별 신용·체크카드 월 지출 구조 교차확인",
        "checked_at": "2026-07-29",
        "published_row_count": None,
        "observation_unit": "공식 API 집계값",
    },
    {
        "id": "CREFIA_MONTHLY_CARD_USAGE",
        "label": "여신금융협회 월별 신용카드 이용실적",
        "url": "https://www.crefia.or.kr/portal/infocenter/statistics/creditcardMonthResultUpdateView.xx",
        "use": "카드 이용규모 보정",
        "checked_at": "2026-07-29",
        "published_row_count": None,
        "observation_unit": "월별 공표값",
    },
    {
        "id": "BOK_PAYMENT_REPORT_2025",
        "label": "한국은행 2025년도 지급결제보고서",
        "url": "https://www.bok.or.kr/portal/bbs/P0000600/view.do?menuNo=200722&nttId=10097493",
        "use": "비현금 지급수단 이용 동향 보정",
        "checked_at": "2026-07-29",
        "published_row_count": None,
        "observation_unit": "공식 보고서 지표",
    },
)


@dataclass(frozen=True)
class PublicBenchmark:
    """한 비교 그룹의 보정 중앙값과 공개 출처 연결정보."""

    code: str
    label: str
    source_available: bool
    simulated_capture_midpoint: int
    spread: int
    source_ids: tuple[str, ...]


# 공공데이터의 대표 소비 바구니를 버전 고정 KB 정책에 적용한 결과다.
# KB 회원 통계가 아니며 화면에서도 '공식 통계 기반 예상 위치'로만 표현한다.
AGE_SIMULATION_OUTPUTS = {
    "20대": 55,
    "30대": 58,
    "40대": 53,
    "50대": 51,
}

ALL_SIMULATION_OUTPUT = 54


def _spend_benchmark(monthly_spend_krw: int) -> PublicBenchmark:
    """월 소비 금액을 넓은 구간으로만 묶어 개인 지출액을 노출하지 않는다."""

    shared_sources = (
        "GYEONGGI_CARD_CONSUMPTION_20250806",
        "INCHEON_FINANCIAL_STATISTICS_API",
        "CREFIA_MONTHLY_CARD_USAGE",
        "BOK_PAYMENT_REPORT_2025",
    )
    if monthly_spend_krw < 500_000:
        label, midpoint = "월 50만원 미만 지출 그룹", 51
    elif monthly_spend_krw < 800_000:
        label, midpoint = "월 50만~79만원 지출 그룹", 54
    elif monthly_spend_krw < 1_200_000:
        label, midpoint = "월 80만~119만원 지출 그룹", 57
    else:
        label, midpoint = "월 120만원 이상 지출 그룹", 55
    return PublicBenchmark(
        code="SAME_SPEND",
        label=label,
        source_available=True,
        simulated_capture_midpoint=midpoint,
        spread=9,
        source_ids=shared_sources,
    )


def _top_percent(capture_rate: int, benchmark: PublicBenchmark) -> int:
    """로지스틱 곡선으로 혜택 포착률을 상위 비율의 완만한 추정치로 바꾼다."""

    distance = (capture_rate - benchmark.simulated_capture_midpoint) / benchmark.spread
    percentile = round(100 / (1 + math.exp(distance)))
    return max(1, min(99, percentile))


def _assessment(top_percent: int) -> str:
    """수치만 제시하지 않고 고객이 이해할 수 있는 네 단계 문장으로 바꾼다."""

    if top_percent <= 20:
        return "공개 통계 그룹과 비교하면 혜택을 매우 잘 챙기는 편이에요."
    if top_percent <= 40:
        return "공개 통계 그룹보다 혜택을 잘 챙기는 편이에요."
    if top_percent <= 60:
        return "공개 통계 그룹과 비슷하게 혜택을 챙기고 있어요."
    return "다음 결제부터 챙길 수 있는 혜택이 더 있어요."


def _result(capture_rate: int, benchmark: PublicBenchmark) -> dict:
    """표본 출처가 있는 그룹만 예상 위치를 만들고 방법·버전을 함께 반환한다."""

    if not benchmark.source_available:
        return {
            "code": benchmark.code,
            "label": benchmark.label,
            "available": False,
            "source_observation_count": VERIFIED_OFFICIAL_OBSERVATION_COUNT,
            "percentile": None,
            "message": "이 조건에 맞는 공개 소비 데이터가 충분하지 않아요.",
            "estimated": True,
            "source_ids": list(benchmark.source_ids),
            "method": BENCHMARK_METHOD,
            "algorithm_version": ALGORITHM_VERSION,
        }
    top_percent = _top_percent(capture_rate, benchmark)
    return {
        "code": benchmark.code,
        "label": benchmark.label,
        "available": True,
        "source_observation_count": VERIFIED_OFFICIAL_OBSERVATION_COUNT,
        "percentile": top_percent,
        "message": _assessment(top_percent),
        "estimated": True,
        "source_ids": list(benchmark.source_ids),
        "method": BENCHMARK_METHOD,
        "algorithm_version": ALGORITHM_VERSION,
    }


def build_benefit_cohorts(
    age_band: str,
    capture_rate: int,
    monthly_spend_krw: int = 500_000,
) -> list[dict]:
    """비슷한 지출 규모·연령대·전체 그룹을 동일 계산 기준으로 만든다."""

    age_midpoint = AGE_SIMULATION_OUTPUTS.get(age_band)
    all_midpoint = ALL_SIMULATION_OUTPUT
    shared_sources = (
        "GYEONGGI_CARD_CONSUMPTION_20250806",
        "INCHEON_FINANCIAL_STATISTICS_API",
        "CREFIA_MONTHLY_CARD_USAGE",
        "BOK_PAYMENT_REPORT_2025",
    )
    benchmarks = (
        _spend_benchmark(monthly_spend_krw),
        PublicBenchmark(
            code="SAME_AGE",
            label=f"{age_band} 그룹",
            source_available=age_midpoint is not None,
            simulated_capture_midpoint=age_midpoint or 54,
            spread=9,
            source_ids=shared_sources,
        ),
        PublicBenchmark(
            code="ALL_CUSTOMERS",
            label="전체 그룹",
            source_available=True,
            simulated_capture_midpoint=all_midpoint,
            spread=11,
            source_ids=shared_sources,
        ),
    )
    return [_result(capture_rate, benchmark) for benchmark in benchmarks]
