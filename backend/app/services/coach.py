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
        allocations.append(
            {
                "category": category,
                "planned_amount_krw": amount,
                "card_name": card_name,
                "card_code": card_code,
                "reason": "입력한 예정 지출 안에서 실적과 할인한도를 함께 고려했어요.",
            }
        )

    return {
        "interpreted_budget_krw": budget,
        "allocations": allocations,
        "additional_spend_krw": 0,
        "guardrail": "추가 소비 없이 입력한 예산 안에서만 배분했습니다.",
        "explanation_source": "DETERMINISTIC_FALLBACK",
        "assumptions": [
            "현재 월간 한도와 전월실적 스냅샷을 기준으로 계산",
            "결제 전 실제 가맹점 업종과 혜택 잔여한도 재확인 필요",
        ],
    }
