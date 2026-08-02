"""자연어 소비 질문을 보유 KB카드의 검수된 혜택 안내로 바꾼다.

질문에 결제금액이 있을 때만 예상 혜택을 계산한다. 금액이 없으면 임의의 거래를
만들지 않고 카드 정책에 적힌 혜택 종류와 적용 조건만 안내한다. 자연어 모델은
업종 단서만 전달할 수 있으며 카드와 금액은 이 모듈이 확정한다.
"""

from __future__ import annotations

import re

from app.domain.catalog import get_catalog
from app.domain.engine import BenefitEngine
from app.domain.performance import resolve_performance_state
from app.domain.types import BenefitRule, CardPolicy, CoachPlanRequest, TransactionContext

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

PROMPT_AMOUNT_PATTERN = re.compile(r"(?<!\d)(\d[\d,]*)\s*(만|천)?\s*원")
PROMPT_MANWON_PATTERN = re.compile(r"(?<!\d)(\d[\d,]*)\s*만(?!\s*원)")


def _declared_amounts_krw(prompt: str) -> list[int]:
    """질문에 사용자가 직접 적은 원·천원·만원 단위 금액만 읽는다."""

    amounts: list[int] = []
    for value, unit in PROMPT_AMOUNT_PATTERN.findall(prompt):
        multiplier = 10_000 if unit == "만" else 1_000 if unit == "천" else 1
        amounts.append(int(value.replace(",", "")) * multiplier)
    amounts.extend(
        int(value.replace(",", "")) * 10_000 for value in PROMPT_MANWON_PATTERN.findall(prompt)
    )
    return amounts


def _selected_contexts(
    prompt: str,
    hint_codes: tuple[str, ...],
) -> list[tuple[str, str, str, str, str]]:
    """LLM과 키워드가 찾은 업종을 중복 없이 검수된 내부 코드로 정리한다."""

    selected: list[tuple[str, str, str, str, str]] = []
    seen: set[str] = set()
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
    if selected:
        return selected
    return [
        ("생활비", "all", "생활 가맹점", "My WE:SH 카드", "KB-MY-WISH"),
    ]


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

    if any(rule.requires_kbpay or "KB_PAY" in rule.payment_methods for rule in policy.rules):
        return "KB_PAY"
    return "KB_CARD"


def _interpreted_budget(prompt: str, budget_limit_krw: int) -> int:
    """문장에 적힌 금액 합계를 읽되 API가 허용한 예산을 넘지 않는다."""

    declared = sum(_declared_amounts_krw(prompt))
    return min(budget_limit_krw, declared) if declared else budget_limit_krw


def _rule_matches_context(
    policy: CardPolicy,
    rule: BenefitRule,
    category: str,
    merchant_name: str,
) -> bool:
    """금액 계산 없이 업종·가맹점 조건이 맞는 정책 규칙인지 확인한다."""

    if category in set(rule.excluded_categories) | set(policy.benefit_exclusions):
        return False
    if rule.categories and "all" not in rule.categories and category not in rule.categories:
        return False
    if rule.merchant_names:
        normalized_merchant = merchant_name.casefold()
        return any(merchant.casefold() in normalized_merchant for merchant in rule.merchant_names)
    return True


def _guide_condition(rule: BenefitRule) -> str:
    """정책값을 바꾸지 않고 고객이 확인할 핵심 적용 조건을 한 줄로 만든다."""

    conditions: list[str] = []
    if rule.requires_kbpay or "KB_PAY" in rule.payment_methods:
        conditions.append("KB Pay 결제")
    if rule.minimum_amount_krw:
        conditions.append(f"건당 {rule.minimum_amount_krw:,}원 이상 이용")
    if rule.minimum_previous_spend_krw:
        conditions.append(f"전월 이용실적 {rule.minimum_previous_spend_krw:,}원 이상")
    if rule.maximum_previous_spend_krw is not None:
        conditions.append(f"전월 이용실적 {rule.maximum_previous_spend_krw:,}원 이하")
    if rule.monthly_cap_krw:
        conditions.append("월 혜택 한도 이내")
    if not conditions:
        return "별도 전월실적 조건 없이 적용돼요."
    return "혜택 조건: " + " · ".join(conditions)


def _benefit_display(rule: BenefitRule, amount_krw: int, benefit_krw: int) -> dict:
    """현금성 혜택과 마일리지를 서로 다른 단위로 표시한다.

    규칙 엔진의 원화 값은 카드 간 우선순위를 정하는 데만 사용한다. 고객에게는
    정책에 명시된 결제 단위별 적립량을 계산해 원화처럼 보이지 않도록 반환한다.
    """

    if rule.reward_type == "MILEAGE":
        value = amount_krw // rule.earning_amount_krw * rule.earning_units
        return {
            "benefit_unit": "MILEAGE",
            "expected_benefit_value": value,
            "expected_benefit_display": f"{value:,}마일리지",
        }
    return {
        "benefit_unit": "KRW",
        "expected_benefit_value": benefit_krw,
        "expected_benefit_display": f"{benefit_krw:,}원",
    }


def _build_benefit_guide(
    *,
    selected_contexts: list[tuple[str, str, str, str, str]],
    owned_card_codes: tuple[str, ...],
    explanation_source: str,
    ai_metadata: dict | None,
) -> dict:
    """금액 없는 질문에는 보유 카드의 정책 혜택과 조건만 반환한다."""

    catalog = get_catalog()
    guides: list[dict] = []
    seen_rules: set[tuple[str, str]] = set()
    for category_label, category, merchant_name, _card_name, _card_code in selected_contexts:
        candidates = []
        for owned_order, card_code in enumerate(owned_card_codes):
            policy = catalog.by_code[card_code]
            current_spend = COACH_CURRENT_SPEND_KRW.get(card_code, 0)
            for rule_order, rule in enumerate(policy.rules):
                if not _rule_matches_context(policy, rule, category, merchant_name):
                    continue
                within_performance = current_spend >= rule.minimum_previous_spend_krw and (
                    rule.maximum_previous_spend_krw is None
                    or current_spend <= rule.maximum_previous_spend_krw
                )
                specificity = int(category in rule.categories) + int(bool(rule.merchant_names))
                candidates.append(
                    (
                        (
                            int(within_performance),
                            specificity,
                            rule.rate_bps,
                            rule.fixed_krw,
                            -owned_order,
                            -rule_order,
                        ),
                        policy,
                        rule,
                    )
                )
        if not candidates:
            continue
        _score, policy, rule = max(candidates, key=lambda item: item[0])
        rule_key = (policy.code, rule.id)
        if rule_key in seen_rules:
            continue
        seen_rules.add(rule_key)
        guides.append(
            {
                "category": category_label,
                "card_name": policy.name,
                "card_code": policy.code,
                "benefit_label": rule.label,
                "condition": _guide_condition(rule),
                "source_url": policy.source_url,
            }
        )

    focus = selected_contexts[0][0]
    if guides:
        headline = f"{focus}에서 받을 수 있는 혜택이에요"
        summary = "지금 가진 카드의 기본 혜택과 적용 조건을 확인했어요."
    else:
        headline = f"{focus}에 바로 적용되는 혜택은 찾지 못했어요"
        summary = "지금 가진 카드의 상품 조건을 기준으로 확인했어요."
    return {
        "in_scope": True,
        "response_mode": "BENEFIT_GUIDE",
        "headline": headline,
        "summary": summary,
        "benefit_guides": guides,
        "owned_card_only": True,
        "explanation_source": explanation_source,
        "ai_metadata": ai_metadata or {},
        "assumptions": ["결제금액이 없어 예상 금액을 만들지 않고 상품의 기본 혜택만 안내했어요."],
    }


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
    owned_code_set = {code for code in owned_card_codes if code in catalog.by_code}
    named_codes = tuple(
        card.code
        for card in catalog.cards
        if card.code in owned_code_set
        and (card.name.casefold() in prompt.casefold() or card.code.casefold() in prompt.casefold())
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
                (trace for trace in result.traces if trace.outcome == "APPLIED"),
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
        "total_expected_benefit_krw": sum(int(check["expected_benefit_krw"]) for check in checks),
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
    owned_codes = tuple(dict.fromkeys(code for code in owned_card_codes if code in catalog.by_code))
    if not owned_codes:
        return build_coach_refusal(
            explanation_source=explanation_source,
            refusal_code="NO_OWNED_CARD",
            ai_metadata=ai_metadata,
        )

    selected = _selected_contexts(prompt, hint_codes)
    if not _declared_amounts_krw(prompt):
        return _build_benefit_guide(
            selected_contexts=selected,
            owned_card_codes=owned_codes,
            explanation_source=explanation_source,
            ai_metadata=ai_metadata,
        )

    if "TAX" in hint_codes or any(term in prompt for term in TAX_TERMS):
        return _build_tax_policy_check(
            request,
            owned_card_codes=owned_codes,
            explanation_source=explanation_source,
            ai_metadata=ai_metadata,
        )

    # 문장에 적힌 합계가 API budget보다 크면 서버 budget을 상한으로 사용한다.
    # 업종별 금액이 명확하면 그대로 연결하고, 부족한 경우에만 균등 배분한다.
    budget = _interpreted_budget(prompt, request.budget_krw)
    mentioned_amounts = [_mentioned_amount_krw(prompt, keyword) for keyword, *_rest in selected]
    if all(amount is not None for amount in mentioned_amounts):
        raw_allocations = [int(amount or 0) for amount in mentioned_amounts]
        raw_total = sum(raw_allocations)
        if raw_total > budget:
            planned_amounts = [amount * budget // raw_total for amount in raw_allocations]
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
            applied_trace = applied_traces[0]
            benefit_label = applied_trace.label
            display_rule = next(rule for rule in policy.rules if rule.id == applied_trace.rule_id)
        elif projected_state.next_tier_benefit_labels:
            benefit_label = projected_state.next_tier_benefit_labels[0]
            display_rule = next(
                (rule for rule in policy.rules if rule.label == benefit_label),
                policy.rules[0],
            )
        else:
            benefit_label = policy.rules[0].label
            display_rule = policy.rules[0]
        benefit_display = _benefit_display(
            display_rule,
            amount,
            benefit_result.expected_benefit_krw,
        )
        benefit_sentence = (
            f"{benefit_display['expected_benefit_display']}를 받을 수 있어요."
            if benefit_display["benefit_unit"] == "MILEAGE"
            else f"{benefit_display['expected_benefit_display']} 혜택을 받을 수 있어요."
        )
        reason = (
            f"{card_name}로 {amount:,}원 결제하면 {benefit_label}으로 {benefit_sentence}"
        )
        allocations.append(
            {
                "category": category_label,
                "planned_amount_krw": amount,
                "card_name": card_name,
                "card_code": card_code,
                "expected_benefit_krw": benefit_result.expected_benefit_krw,
                **benefit_display,
                "benefit_label": benefit_label,
                "performance_gap_krw": performance_gap,
                "remaining_after_plan_krw": (projected_state.remaining_to_next_tier_krw),
                "current_month_spend_krw": current_spend,
                "current_tier_spend_krw": current_state.current_tier_spend_krw,
                "next_tier_spend_krw": current_state.next_tier_spend_krw,
                "projected_tier_spend_krw": projected_state.current_tier_spend_krw,
                "next_tier_benefit_labels": list(current_state.next_tier_benefit_labels),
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
    guardrail = f"가장 가까운 다음 혜택 구간까지 {nearest_gap:,}원 남았어요." if nearest_gap else ""
    units = {allocation["benefit_unit"] for allocation in allocations}
    if units == {"MILEAGE"}:
        total_expected_benefit_display = (
            f"{sum(allocation['expected_benefit_value'] for allocation in allocations):,}마일리지"
        )
    elif units == {"KRW"}:
        total_expected_benefit_display = (
            f"{sum(allocation['expected_benefit_value'] for allocation in allocations):,}원"
        )
    else:
        total_expected_benefit_display = "카드별 혜택"
    return {
        "in_scope": True,
        "interpreted_budget_krw": budget,
        "total_expected_benefit_krw": sum(
            allocation["expected_benefit_krw"] for allocation in allocations
        ),
        "total_expected_benefit_display": total_expected_benefit_display,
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
        message = "카드번호 같은 개인정보는 입력하지 말아 주세요. 결제할 곳과 금액만 알려주세요."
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
