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
    prompt = request.prompt.strip()
    selected = []
    seen = set()
    for keyword, (_, card_name, card_code) in CATEGORY_HINTS.items():
        if keyword in prompt and card_code not in seen:
            selected.append((keyword, card_name, card_code))
            seen.add(card_code)
    if not selected:
        selected = [
            ("생활비", "My WE:SH 카드", "KB-MY-WISH"),
            ("나머지", "ALL 카드", "KB-ALL"),
        ]

    amounts = [
        int(value.replace(",", "")) * 10_000 for value in re.findall(r"(\d[\d,]*)\s*만", prompt)
    ]
    declared = sum(amounts)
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
                    f"{performance_gap:,}원 더 이용하면 다음 실적 구간에 도달해요."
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
        "guardrail": f"가장 가까운 다음 실적 구간까지 {nearest_gap:,}원 남았어요.",
        "explanation_source": "DETERMINISTIC_FALLBACK",
        "assumptions": [
            "현재 카드별 이용금액을 기준으로 다음 실적 구간을 계산",
            "결제 전 실제 가맹점 업종과 카드별 혜택 조건 확인 필요",
        ],
    }
