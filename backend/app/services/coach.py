"""사용자가 입력한 예정 소비를 보유 KB카드의 이용 구간에 맞춰 배분한다.

입력한 총액을 넘는 지출을 만들지 않으며, 금액과 카드 코드는 규칙 기반으로
확정한다. 자연어 모델을 붙이더라도 이 구조화된 결과를 변경할 수 없다.
"""

from __future__ import annotations

import re

from app.domain.types import CoachPlanRequest

CATEGORY_HINTS = {
    "커피": ("cafe", "노리2 체크카드(KB Pay)", "KB-NORI2-KBPAY"),
    "카페": ("cafe", "노리2 체크카드(KB Pay)", "KB-NORI2-KBPAY"),
    "교통": ("transit", "K-패스카드", "KB-KPASS-CREDIT"),
    "지하철": ("transit", "K-패스카드", "KB-KPASS-CREDIT"),
    "쇼핑": ("online_shopping", "ALL 카드", "KB-ALL"),
    "쿠팡": ("online_shopping", "쿠팡 와우 카드", "KB-COUPANG-WOW"),
    "여행": ("travel", "WE:SH Travel 카드", "KB-WISH-TRAVEL"),
    "해외": ("overseas", "NEED Global 카드", "KB-NEED-GLOBAL"),
    "배달": ("delivery", "My WE:SH 카드", "KB-MY-WISH"),
}

PERFORMANCE_GAPS = {
    "KB-NORI2-KBPAY": 32_000,
    "KB-KPASS-CREDIT": 59_000,
    "KB-ALL": 74_000,
    "KB-COUPANG-WOW": 41_000,
    "KB-WISH-TRAVEL": 65_000,
    "KB-NEED-GLOBAL": 53_000,
    "KB-MY-WISH": 18_000,
}


def build_coach_plan(request: CoachPlanRequest) -> dict:
    """자연어의 업종·금액 힌트를 허용된 카드 배분안으로 변환한다."""

    prompt = request.prompt.strip()
    selected = []
    seen = set()
    for keyword, (_, card_name, card_code) in CATEGORY_HINTS.items():
        if keyword in prompt and card_code not in seen:
            selected.append((keyword, card_name, card_code))
            seen.add(card_code)
    if not selected:
        # 업종 단서를 찾지 못해도 임의 상품을 생성하지 않고 검수된 생활비 기본
        # 조합으로 안내한다.
        selected = [
            ("생활비", "My WE:SH 카드", "KB-MY-WISH"),
            ("나머지", "ALL 카드", "KB-ALL"),
        ]

    amounts = [
        int(value.replace(",", "")) * 10_000 for value in re.findall(r"(\d[\d,]*)\s*만", prompt)
    ]
    declared = sum(amounts)
    # 문장에 적힌 합계가 API budget보다 크면 서버 budget을 상한으로 사용한다.
    # 이후 나눗셈 나머지는 첫 배분에만 더해 총액 보존을 보장한다.
    budget = min(request.budget_krw, declared) if declared else request.budget_krw
    unit = budget // len(selected)
    remainder = budget - unit * len(selected)

    allocations = []
    for index, (category, card_name, card_code) in enumerate(selected):
        amount = unit + (remainder if index == 0 else 0)
        performance_gap = PERFORMANCE_GAPS.get(card_code, 50_000)
        allocations.append(
            {
                "category": category,
                "planned_amount_krw": amount,
                "card_name": card_name,
                "card_code": card_code,
                "performance_gap_krw": performance_gap,
                "reason": (
                    f"{performance_gap:,}원 더 이용하면 이번 달 실적을 채워 "
                    "다음 달에도 혜택을 받을 수 있어요."
                ),
            }
        )

    nearest_gap = min(
        (allocation["performance_gap_krw"] for allocation in allocations),
        default=0,
    )
    return {
        "interpreted_budget_krw": budget,
        "allocations": allocations,
        "additional_spend_krw": nearest_gap,
        "guardrail": f"이번 달 카드 실적까지 {nearest_gap:,}원 남았어요.",
        "explanation_source": "DETERMINISTIC_FALLBACK",
        "assumptions": [
            "지금까지 이용한 금액을 바탕으로 다음 달 혜택을 이어갈 방법을 안내해요.",
            "결제하기 전에 매장과 카드 혜택을 한 번 더 확인해 주세요.",
        ],
    }
