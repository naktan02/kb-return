"""사용자가 입력한 예정 소비를 보유 KB카드의 이용 구간에 맞춰 배분한다.

입력한 총액을 넘는 지출을 만들지 않으며, 금액과 카드 코드는 규칙 기반으로
확정한다. 자연어 모델을 붙이더라도 이 구조화된 결과를 변경할 수 없다.
"""

from __future__ import annotations

import re

from app.domain.catalog import get_catalog
from app.domain.engine import BenefitEngine
from app.domain.performance import resolve_performance_state
from app.domain.types import CoachPlanRequest, TransactionContext

CATEGORY_HINT_CODES = {
    "CAFE": ("커피", "cafe", "스타벅스", "노리2 체크카드(KB Pay)", "KB-NORI2-KBPAY"),
    "TRANSIT": ("교통", "transit", "서울교통공사", "K-패스카드", "KB-KPASS-CREDIT"),
    "ONLINE_SHOPPING": (
        "쇼핑",
        "online_shopping",
        "온라인 쇼핑",
        "ALL 카드",
        "KB-ALL",
    ),
    "COUPANG": (
        "쿠팡",
        "online_shopping",
        "쿠팡",
        "쿠팡 와우 카드",
        "KB-COUPANG-WOW",
    ),
    "TRAVEL": ("여행", "travel", "여행사", "WE:SH Travel 카드", "KB-WISH-TRAVEL"),
    "OVERSEAS": (
        "해외",
        "overseas",
        "해외 가맹점",
        "NEED Global 카드",
        "KB-NEED-GLOBAL",
    ),
    "DELIVERY": (
        "배달",
        "delivery",
        "배달의민족",
        "My WE:SH 카드",
        "KB-MY-WISH",
    ),
}
CATEGORY_HINTS = {
    "커피": ("cafe", "스타벅스", "노리2 체크카드(KB Pay)", "KB-NORI2-KBPAY"),
    "카페": ("cafe", "스타벅스", "노리2 체크카드(KB Pay)", "KB-NORI2-KBPAY"),
    "교통": ("transit", "서울교통공사", "K-패스카드", "KB-KPASS-CREDIT"),
    "지하철": ("transit", "서울교통공사", "K-패스카드", "KB-KPASS-CREDIT"),
    "쇼핑": ("online_shopping", "온라인 쇼핑", "ALL 카드", "KB-ALL"),
    "쿠팡": ("online_shopping", "쿠팡", "쿠팡 와우 카드", "KB-COUPANG-WOW"),
    "여행": ("travel", "여행사", "WE:SH Travel 카드", "KB-WISH-TRAVEL"),
    "해외": ("overseas", "해외 가맹점", "NEED Global 카드", "KB-NEED-GLOBAL"),
    "배달": ("delivery", "배달의민족", "My WE:SH 카드", "KB-MY-WISH"),
}
TAX_TERMS = ("세금", "지방세", "국세", "재산세", "자동차세", "종합소득세", "부가가치세")

COACH_CURRENT_SPEND_KRW = {
    "KB-NORI2-KBPAY": 268_000,
    "KB-KPASS-CREDIT": 241_000,
    "KB-ALL": 326_000,
    "KB-COUPANG-WOW": 0,
    "KB-WISH-TRAVEL": 335_000,
    "KB-NEED-GLOBAL": 347_000,
    "KB-MY-WISH": 382_000,
}


def _mentioned_amount_krw(prompt: str, keyword: str) -> int | None:
    """업종 뒤에 적힌 '10만원' 형식의 금액을 해당 업종과 연결한다."""

    matched = re.search(
        rf"{re.escape(keyword)}[^0-9]{{0,14}}(\d[\d,]*)\s*만",
        prompt,
    )
    if matched is None:
        return None
    return int(matched.group(1).replace(",", "")) * 10_000


def _payment_method_for(policy) -> str:
    """해당 상품의 검수 정책이 요구하는 결제수단을 코치 계산에 적용한다."""

    if any(
        rule.requires_kbpay or "KB_PAY" in rule.payment_methods
        for rule in policy.rules
    ):
        return "KB_PAY"
    return "KB_CARD"


def _interpreted_budget(prompt: str, budget_limit_krw: int) -> int:
    """문장에 적힌 만원 단위 금액을 읽되 API가 허용한 예산을 넘지 않는다."""

    amounts = [
        int(value.replace(",", "")) * 10_000
        for value in re.findall(r"(\d[\d,]*)\s*만", prompt)
    ]
    declared = sum(amounts)
    return min(budget_limit_krw, declared) if declared else budget_limit_krw


def _build_tax_policy_check(
    request: CoachPlanRequest,
    *,
    owned_card_codes: tuple[str, ...],
    explanation_source: str,
    ai_metadata: dict | None,
) -> dict:
    """지방세 결제의 혜택 제공과 전월실적 산입 여부를 카드별로 분리한다."""

    catalog = get_catalog()
    prompt = request.prompt.strip()
    budget = _interpreted_budget(prompt, request.budget_krw)
    owned_code_set = {
        code for code in owned_card_codes if code in catalog.by_code
    }
    named_codes = tuple(
        card.code
        for card in catalog.cards
        if card.code in owned_code_set
        and (
            card.name.casefold() in prompt.casefold()
            or card.code.casefold() in prompt.casefold()
        )
    )
    candidate_codes = named_codes or tuple(
        code for code in owned_card_codes if code in catalog.by_code
    )

    engine = BenefitEngine(catalog)
    checks = []
    for card_code in dict.fromkeys(candidate_codes):
        policy = catalog.by_code[card_code]
        current_spend = COACH_CURRENT_SPEND_KRW.get(card_code, 0)
        result = engine.evaluate_card(
            policy,
            TransactionContext(
                merchant_name="지방세 납부",
                merchant_category="tax",
                amount_krw=budget,
                actual_reward_krw=None,
                payment_method=_payment_method_for(policy),
                previous_month_spend_krw=current_spend,
            ),
        )
        benefit_eligible = result.expected_benefit_krw > 0
        performance_eligible = "tax" not in policy.performance_exclusions
        if benefit_eligible:
            applied = max(
                (
                    trace
                    for trace in result.traces
                    if trace.outcome == "APPLIED"
                ),
                key=lambda trace: trace.applied_benefit_krw,
            )
            benefit_reason = (
                f"{applied.label}으로 {result.expected_benefit_krw:,}원 혜택을 받을 수 있어요."
            )
        else:
            benefit_reason = "지방세 납부는 혜택 제공 대상에서 제외돼요."
        checks.append(
            {
                "card_code": policy.code,
                "card_name": policy.name,
                "benefit_eligible": benefit_eligible,
                "expected_benefit_krw": result.expected_benefit_krw,
                "benefit_reason": benefit_reason,
                "performance_eligible": performance_eligible,
                "performance_reason": (
                    "다음 달 카드 실적에 포함돼요."
                    if performance_eligible
                    else "다음 달 카드 실적에 포함되지 않아요."
                ),
                "policy_version": policy.policy_version,
                "source_url": policy.source_url,
                "source_checked_at": policy.source_checked_at,
            }
        )

    benefit_checks = [check for check in checks if check["benefit_eligible"]]
    performance_checks = [check for check in checks if check["performance_eligible"]]
    if benefit_checks:
        headline = "지방세 혜택을 받을 수 있는 카드를 찾았어요"
        summary = "카드별 혜택과 다음 달 실적 반영 여부를 함께 확인했어요."
    elif performance_checks:
        headline = "혜택은 없지만 실적에 포함되는 카드가 있어요"
        summary = "지방세 납부 전 카드별 조건을 확인해 보세요."
    else:
        headline = "지방세는 혜택과 실적에서 제외돼요"
        summary = "지금 가진 KB국민카드의 상품 조건을 기준으로 확인했어요."

    return {
        "in_scope": True,
        "response_mode": "POLICY_CHECK",
        "headline": headline,
        "summary": summary,
        "interpreted_budget_krw": budget,
        "total_expected_benefit_krw": sum(
            int(check["expected_benefit_krw"]) for check in checks
        ),
        "allocations": [],
        "policy_checks": checks,
        "additional_spend_krw": 0,
        "guardrail": "",
        "owned_card_only": True,
        "explanation_source": explanation_source,
        "ai_metadata": ai_metadata or {},
        "assumptions": [
            "혜택 제공과 다음 달 실적 반영 여부를 카드별 상품 조건으로 따로 확인했어요."
        ],
    }


def build_coach_plan(
    request: CoachPlanRequest,
    *,
    hint_codes: tuple[str, ...] = (),
    owned_card_codes: tuple[str, ...] = (),
    explanation_source: str = "DETERMINISTIC_FALLBACK",
    ai_metadata: dict | None = None,
) -> dict:
    """자연어 질문을 보유 카드 안의 결제금액과 예상 혜택으로 변환한다.

    LLM이 전달한 업종 단서는 가맹점 맥락을 정하는 데만 사용한다. 최종 카드는
    세션에 등록된 보유 카드 각각을 동일한 정책 엔진으로 계산한 뒤 가장 큰 혜택을
    주는 상품으로 확정한다. 따라서 상품명이 질문이나 모델 응답에 포함되더라도
    보유하지 않은 카드는 추천 결과에 들어갈 수 없다.
    """

    prompt = request.prompt.strip()
    catalog = get_catalog()
    owned_codes = tuple(
        dict.fromkeys(
            code for code in owned_card_codes if code in catalog.by_code
        )
    )
    if not owned_codes:
        return build_coach_refusal(
            explanation_source=explanation_source,
            refusal_code="NO_OWNED_CARD",
            ai_metadata=ai_metadata,
        )

    if "TAX" in hint_codes or any(term in prompt for term in TAX_TERMS):
        return _build_tax_policy_check(
            request,
            owned_card_codes=owned_codes,
            explanation_source=explanation_source,
            ai_metadata=ai_metadata,
        )
    selected = []
    seen = set()
    for hint_code in hint_codes:
        candidate = CATEGORY_HINT_CODES.get(hint_code)
        if candidate is None or candidate[-1] in seen:
            continue
        selected.append(candidate)
        seen.add(candidate[-1])
    for keyword, (category, merchant_name, card_name, card_code) in CATEGORY_HINTS.items():
        if keyword in prompt and card_code not in seen:
            selected.append((keyword, category, merchant_name, card_name, card_code))
            seen.add(card_code)
    if not selected:
        # 업종 단서를 찾지 못해도 임의 상품을 생성하지 않고 검수된 생활비 기본
        # 조합으로 안내한다.
        selected = [
            ("생활비", "all", "생활 가맹점", "My WE:SH 카드", "KB-MY-WISH"),
            ("나머지", "all", "국내 가맹점", "ALL 카드", "KB-ALL"),
        ]

    # 문장에 적힌 합계가 API budget보다 크면 서버 budget을 상한으로 사용한다.
    # 업종별 금액이 명확하면 그대로 연결하고, 부족한 경우에만 균등 배분한다.
    budget = _interpreted_budget(prompt, request.budget_krw)
    mentioned_amounts = [
        _mentioned_amount_krw(prompt, keyword) for keyword, *_rest in selected
    ]
    if all(amount is not None for amount in mentioned_amounts):
        raw_allocations = [int(amount or 0) for amount in mentioned_amounts]
        raw_total = sum(raw_allocations)
        if raw_total > budget:
            planned_amounts = [
                amount * budget // raw_total for amount in raw_allocations
            ]
            planned_amounts[0] += budget - sum(planned_amounts)
        else:
            planned_amounts = raw_allocations
    else:
        unit = budget // len(selected)
        planned_amounts = [unit for _ in selected]
        planned_amounts[0] += budget - sum(planned_amounts)

    allocations = []
    engine = BenefitEngine(catalog)
    for index, (category_label, category, merchant_name, _card_name, _card_code) in enumerate(
        selected
    ):
        amount = planned_amounts[index]
        evaluated_cards = []
        for owned_order, card_code in enumerate(owned_codes):
            policy = catalog.by_code[card_code]
            current_spend = COACH_CURRENT_SPEND_KRW.get(card_code, 0)
            current_state = resolve_performance_state(policy, current_spend)
            projected_state = resolve_performance_state(
                policy,
                current_spend + amount,
            )
            performance_for_benefit = max(
                current_spend,
                projected_state.current_tier_spend_krw,
            )
            benefit_result = engine.evaluate_card(
                policy,
                TransactionContext(
                    merchant_name=merchant_name,
                    merchant_category=category,
                    amount_krw=amount,
                    actual_reward_krw=None,
                    payment_method=_payment_method_for(policy),
                    previous_month_spend_krw=performance_for_benefit,
                ),
            )
            applied_traces = [
                trace
                for trace in benefit_result.traces
                if trace.outcome == "APPLIED" and trace.applied_benefit_krw > 0
            ]
            evaluated_cards.append(
                (
                    (
                        benefit_result.expected_benefit_krw,
                        int(bool(applied_traces)),
                        -projected_state.remaining_to_next_tier_krw,
                        -owned_order,
                    ),
                    policy,
                    current_spend,
                    current_state,
                    projected_state,
                    benefit_result,
                    applied_traces,
                )
            )

        (
            _score,
            policy,
            current_spend,
            current_state,
            projected_state,
            benefit_result,
            applied_traces,
        ) = max(evaluated_cards, key=lambda item: item[0])
        card_code = policy.code
        card_name = policy.name
        performance_gap = current_state.remaining_to_next_tier_krw
        if applied_traces:
            benefit_label = applied_traces[0].label
        elif projected_state.next_tier_benefit_labels:
            benefit_label = projected_state.next_tier_benefit_labels[0]
        else:
            benefit_label = policy.rules[0].label
        reason = (
            f"{card_name}로 {amount:,}원 결제하면 {benefit_label}으로 "
            f"{benefit_result.expected_benefit_krw:,}원 혜택을 받을 수 있어요."
        )
        allocations.append(
            {
                "category": category_label,
                "planned_amount_krw": amount,
                "card_name": card_name,
                "card_code": card_code,
                "expected_benefit_krw": benefit_result.expected_benefit_krw,
                "benefit_label": benefit_label,
                "performance_gap_krw": performance_gap,
                "remaining_after_plan_krw": (
                    projected_state.remaining_to_next_tier_krw
                ),
                "current_month_spend_krw": current_spend,
                "current_tier_spend_krw": current_state.current_tier_spend_krw,
                "next_tier_spend_krw": current_state.next_tier_spend_krw,
                "projected_tier_spend_krw": projected_state.current_tier_spend_krw,
                "next_tier_benefit_labels": list(
                    current_state.next_tier_benefit_labels
                ),
                "reason": reason,
            }
        )

    nearest_gap = min(
        (
            allocation["remaining_after_plan_krw"]
            for allocation in allocations
            if allocation["remaining_after_plan_krw"] > 0
        ),
        default=0,
    )
    guardrail = (
        f"가장 가까운 다음 혜택 구간까지 {nearest_gap:,}원 남았어요."
        if nearest_gap
        else ""
    )
    return {
        "in_scope": True,
        "interpreted_budget_krw": budget,
        "total_expected_benefit_krw": sum(
            allocation["expected_benefit_krw"] for allocation in allocations
        ),
        "allocations": allocations,
        "additional_spend_krw": nearest_gap,
        "guardrail": guardrail,
        "owned_card_only": True,
        "explanation_source": explanation_source,
        "ai_metadata": ai_metadata or {},
        "assumptions": [
            "지금까지 이용한 금액을 바탕으로 다음 달 혜택을 이어갈 방법을 안내해요.",
            "결제하기 전에 매장과 카드 혜택을 한 번 더 확인해 주세요.",
        ],
    }


def build_coach_refusal(
    *,
    explanation_source: str,
    refusal_code: str,
    ai_metadata: dict | None = None,
) -> dict:
    """서비스 범위를 벗어난 질문에 카드 추천을 만들지 않고 안내만 반환한다."""

    if refusal_code == "SENSITIVE_DATA":
        message = (
            "카드번호 같은 개인정보는 입력하지 말아 주세요. "
            "결제할 곳과 금액만 알려주세요."
        )
    elif refusal_code == "UNSAFE_CONTENT":
        message = "이 질문은 도와드리기 어려워요. 카드 혜택과 결제 계획을 물어봐 주세요."
    elif refusal_code == "NO_OWNED_CARD":
        message = "먼저 보유한 KB국민카드를 확인해 주세요. 확인된 카드 안에서 혜택을 찾아드릴게요."
    else:
        message = (
            "KB국민카드 혜택과 결제 계획에 관한 질문만 도와드릴 수 있어요. "
            "결제할 곳과 금액을 알려주세요."
        )
    return {
        "in_scope": False,
        "message": message,
        "suggestions": [
            "커피에 10만원 쓰면 어떤 혜택이 있어요?",
            "쿠팡에서 20만원 결제하면 얼마를 아낄 수 있어요?",
        ],
        "explanation_source": explanation_source,
        "refusal_code": refusal_code,
        "ai_metadata": ai_metadata or {},
    }
