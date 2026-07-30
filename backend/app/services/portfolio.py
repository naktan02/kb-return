"""보유 카드 상태와 지금 필요한 행동을 같은 기준으로 만든다.

화면마다 서로 다른 문구를 고르는 대신, 보유 여부·이번 달 이용금액·다음 혜택
조건을 먼저 계산하고 그 결과에서 한 가지 우선 행동을 선택한다. 금액은 정책이나
세션에 저장된 원 단위 정수만 사용한다.
"""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.catalog import PolicyCatalog
from app.domain.performance import (
    PerformanceState,
    build_performance_tiers,
    resolve_performance_state,
)
from app.domain.product_catalog import get_product_catalog
from app.domain.types import CardPolicy, EventType
from app.infrastructure.models import (
    BenefitCalculationEntry,
    BenefitCalculationRun,
    PaymentTransactionEvent,
)
from app.services.calculations import (
    current_month_spend_by_card_from_ledger,
    month_window,
    previous_month_spend_by_card_from_ledger,
)

# 합성 세션의 월중 진행 상태다. 실 연계에서는 카드 승인 월간 투영으로 교체되며
# 아래 서비스 계약과 화면 응답은 그대로 유지된다.
SCENARIO_SPEND_STATE: dict[str, dict[str, int]] = {
    "young_professional": {
        "KB-MY-WISH": 382_000,
        "KB-NORI2-KBPAY": 248_000,
        "KB-KPASS-CHECK": 228_000,
        "KB-NORI2-PLAY": 185_000,
    },
    "family_manager": {
        "KB-WISH-TOGETHER": 755_000,
        "KB-GOODDAY": 455_000,
        "KB-EASY-ON": 468_000,
    },
    "global_nomad": {
        "KB-WISH-TRAVEL": 440_000,
        "KB-TRAVELERS-SPECIAL": 186_000,
        "KB-NEED-GLOBAL": 386_000,
        "KB-SKYPASS-PLATINUM": 520_000,
    },
    "active_local": {
        "KB-OUR-NEIGHBORHOOD": 164_000,
        "KB-GOODDAY": 610_000,
        "KB-BIZ-PRIME": 665_000,
    },
}


def _performance_payload(
    policy: CardPolicy,
    *,
    previous_month_spend_krw: int,
    current_month_spend_krw: int,
) -> dict:
    """전월 적용 구간과 이번 달의 다음 구간 준비 상태를 한 계약으로 만든다."""

    current_benefit = resolve_performance_state(
        policy,
        previous_month_spend_krw,
    )
    next_month = resolve_performance_state(
        policy,
        current_month_spend_krw,
    )
    tiers = build_performance_tiers(policy)
    return {
        # 기존 소비자와의 호환 필드다. 다음 구간 안내는 이번 달 이용금액을 기준으로
        # 하며, 실적 조건이 없는 카드는 next_tier_spend_krw를 None으로 보낸다.
        "next_tier_spend_krw": next_month.next_tier_spend_krw,
        "remaining_to_tier_krw": next_month.remaining_to_next_tier_krw,
        "performance_met": next_month.base_tier_met,
        "capture_rate": (
            min(
                100,
                current_month_spend_krw
                * 100
                // max(1, next_month.highest_tier_spend_krw),
            )
            if next_month.highest_tier_spend_krw
            else 100
        ),
        "has_performance_tiers": bool(tiers),
        "all_tiers_met": next_month.all_tiers_met,
        "highest_tier_spend_krw": next_month.highest_tier_spend_krw,
        "tier_progress_percent": next_month.progress_to_next_tier_percent,
        "current_benefit_tier_spend_krw": current_benefit.current_tier_spend_krw,
        "current_benefit_labels": list(current_benefit.current_benefit_labels),
        "projected_tier_spend_krw": next_month.current_tier_spend_krw,
        "projected_benefit_labels": list(next_month.current_benefit_labels),
        "next_tier_benefit_labels": list(next_month.next_tier_benefit_labels),
        "performance_tiers": [
            {
                "threshold_krw": tier.threshold_krw,
                "benefit_rule_ids": list(tier.benefit_rule_ids),
                "benefit_labels": list(tier.benefit_labels),
                "unlocked_benefit_labels": list(tier.unlocked_benefit_labels),
                "current_benefit_achieved": (
                    previous_month_spend_krw >= tier.threshold_krw
                ),
                "next_month_status": _tier_status(
                    tier.threshold_krw,
                    next_month,
                ),
            }
            for tier in tiers
        ],
    }


def _tier_status(threshold_krw: int, state: PerformanceState) -> str:
    if state.qualifying_spend_krw >= threshold_krw:
        return "ACHIEVED"
    if state.next_tier_spend_krw == threshold_krw:
        return "NEXT"
    return "LOCKED"


def _stable_usage(card_code: str, rule_id: str, cap_krw: int) -> int:
    """같은 세션 화면에서 흔들리지 않는 혜택 사용액을 만든다."""

    digest = hashlib.sha256(f"{card_code}:{rule_id}".encode()).digest()
    percentage = 35 + digest[0] % 51
    return cap_krw * percentage // 100


def _complete_performance_guidance(card: dict) -> dict:
    """다음 혜택 구간에 가장 가까운 카드의 한 가지 행동을 안내한다."""

    remaining = int(card["remaining_to_tier_krw"])
    return {
        "kind": "COMPLETE_PERFORMANCE",
        "eyebrow": "조금만 더 이용하면 다음 달에도 혜택을 받을 수 있어요.",
        "title": f"{card['card_name']}로 {remaining:,}원 더 이용해 보세요.",
        "body": "",
        "cta_label": "자세히 알아보기",
        "href": "/workspace/navigator",
        "card_code": card["card_code"],
        "card_name": card["card_name"],
        "card_image_url": card["image_url"],
        "card_accent": card["accent"],
        "amount_krw": remaining,
    }


def build_navigator_state(persona: dict, catalog: PolicyCatalog) -> dict:
    """보유 카드별 실적과 혜택 영역 사용 현황을 구성한다."""

    owned_codes = [
        code for code in persona.get("owned_cards", []) if code in catalog.by_code
    ]
    scenario_code = str(persona.get("scenario_code") or "")
    spend_state = SCENARIO_SPEND_STATE.get(scenario_code, {})
    fallback_spend = int(persona.get("previous_month_spend_krw") or 450_000)
    cards: list[dict] = []
    product_profiles = get_product_catalog().by_code

    for index, card_code in enumerate(owned_codes):
        policy = catalog.by_code[card_code]
        current = int(
            spend_state.get(
                card_code,
                max(0, fallback_spend * (58 - index * 8) // 100),
            )
        )
        previous = current
        meters: list[dict] = []
        seen_labels: set[str] = set()
        for rule in policy.rules:
            if rule.monthly_cap_krw <= 0 or rule.label in seen_labels:
                continue
            seen_labels.add(rule.label)
            meters.append(
                {
                    "rule_id": rule.id,
                    "label": rule.label,
                    "used_krw": _stable_usage(
                        card_code,
                        rule.id,
                        rule.monthly_cap_krw,
                    ),
                    "cap_krw": rule.monthly_cap_krw,
                    "minimum_previous_spend_krw": rule.minimum_previous_spend_krw,
                    "available_this_month": (
                        previous >= rule.minimum_previous_spend_krw
                        and (
                            rule.maximum_previous_spend_krw is None
                            or previous <= rule.maximum_previous_spend_krw
                        )
                    ),
                }
            )
            if len(meters) == 3:
                break
        # 원장 없이 홈 브리핑을 만들 때도 카드별 고정 시나리오 금액을 사용한다.
        # 모든 카드에 고객 총액을 복제하면 실적 구간이 과대 표시되므로 전월·당월
        # 모두 해당 카드의 시연 금액으로 제한한다.
        performance = _performance_payload(
            policy,
            previous_month_spend_krw=previous,
            current_month_spend_krw=current,
        )
        cards.append(
            {
                "card_code": card_code,
                "card_name": policy.name,
                "previous_month_spend_krw": previous,
                "current_month_spend_krw": current,
                "accent": policy.accent,
                "image_url": (
                    product_profiles[card_code].image_url
                    or f"/cards/{card_code}.png"
                    if card_code in product_profiles
                    else f"/cards/{card_code}.png"
                ),
                "meters": meters,
                **performance,
            }
        )

    incomplete = [
        card
        for card in cards
        if card["next_tier_spend_krw"] is not None
        and card["remaining_to_tier_krw"] > 0
    ]
    incomplete.sort(key=lambda card: card["remaining_to_tier_krw"])
    if incomplete:
        guidance = _complete_performance_guidance(incomplete[0])
    else:
        guidance = {
            "kind": "USE_OWNED_CARD",
            "eyebrow": "다음 달 혜택 구간을 모두 준비했어요.",
            "title": "가까운 곳에서 잘 맞는 내 카드를 찾아볼까요?",
            "body": "지금 가진 카드로 받을 수 있는 혜택부터 함께 찾아볼게요.",
            "cta_label": "가까운 혜택 만나기",
            "href": "/workspace/map",
            "card_code": cards[0]["card_code"] if cards else None,
            "card_name": cards[0]["card_name"] if cards else None,
            "card_image_url": cards[0]["image_url"] if cards else None,
            "card_accent": cards[0]["accent"] if cards else None,
            "amount_krw": None,
        }
    return {
        "cards": cards,
        "guidance": guidance,
    }


async def build_navigator_state_from_ledger(
    session: AsyncSession,
    *,
    user_id: UUID,
    persona: dict,
    catalog: PolicyCatalog,
) -> dict:
    """실제 결제 원장으로 보유 KB 카드의 이번 달 혜택 사용 상태를 만든다."""

    owned_codes = [code for code in persona.get("owned_cards", []) if code in catalog.by_code]
    if not owned_codes:
        return {"cards": [], "guidance": build_navigator_state(persona, catalog)["guidance"]}

    current_time = datetime.now(UTC)
    month_start, next_month = month_window(current_time)
    rows = await session.execute(
        select(
            PaymentTransactionEvent.card_product_code,
            BenefitCalculationEntry.traces,
        )
        .join(
            BenefitCalculationRun,
            BenefitCalculationRun.transaction_event_id == PaymentTransactionEvent.id,
        )
        .join(BenefitCalculationEntry, BenefitCalculationEntry.run_id == BenefitCalculationRun.id)
        .where(
            PaymentTransactionEvent.user_id == user_id,
            PaymentTransactionEvent.card_product_code == BenefitCalculationEntry.card_code,
            PaymentTransactionEvent.card_product_code.in_(owned_codes),
            PaymentTransactionEvent.event_type == EventType.APPROVAL.value,
            PaymentTransactionEvent.occurred_at >= month_start,
            PaymentTransactionEvent.occurred_at < next_month,
        )
    )

    used_by_rule = {card_code: {} for card_code in owned_codes}
    for card_code, traces in rows.all():
        code = str(card_code)
        for trace in traces:
            if trace.get("outcome") != "APPLIED":
                continue
            rule_id = str(trace.get("rule_id") or "")
            if rule_id:
                used_by_rule[code][rule_id] = used_by_rule[code].get(rule_id, 0) + int(
                    trace.get("applied_benefit_krw") or 0
                )

    previous_spend = await previous_month_spend_by_card_from_ledger(
        session,
        user_id=user_id,
        occurred_at=current_time,
        catalog=catalog,
    )
    ledger_current_spend = await current_month_spend_by_card_from_ledger(
        session,
        user_id=user_id,
        occurred_at=current_time,
        catalog=catalog,
    )
    current_spend = {
        card_code: ledger_current_spend.get(card_code, 0)
        for card_code in owned_codes
    }
    product_profiles = get_product_catalog().by_code
    cards: list[dict] = []
    for card_code in owned_codes:
        policy = catalog.by_code[card_code]
        previous = previous_spend.get(card_code, 0)
        current = current_spend[card_code]
        meters = [
            {
                "rule_id": rule.id,
                "label": rule.label,
                "used_krw": used_by_rule[card_code].get(rule.id, 0),
                "cap_krw": rule.monthly_cap_krw,
                "minimum_previous_spend_krw": rule.minimum_previous_spend_krw,
                "available_this_month": (
                    previous >= rule.minimum_previous_spend_krw
                    and (
                        rule.maximum_previous_spend_krw is None
                        or previous <= rule.maximum_previous_spend_krw
                    )
                ),
            }
            for rule in policy.rules
            if rule.monthly_cap_krw > 0
        ]
        performance = _performance_payload(
            policy,
            previous_month_spend_krw=previous,
            current_month_spend_krw=current,
        )
        cards.append(
            {
                "card_code": card_code,
                "card_name": policy.name,
                "previous_month_spend_krw": previous,
                "current_month_spend_krw": current,
                "accent": policy.accent,
                "image_url": (
                    product_profiles[card_code].image_url
                    or f"/cards/{card_code}.png"
                    if card_code in product_profiles
                    else f"/cards/{card_code}.png"
                ),
                "meters": meters,
                **performance,
            }
        )

    incomplete = sorted(
        (
            card
            for card in cards
            if card["next_tier_spend_krw"] is not None
            and card["remaining_to_tier_krw"] > 0
        ),
        key=lambda card: card["remaining_to_tier_krw"],
    )
    if incomplete:
        guidance = _complete_performance_guidance(incomplete[0])
    else:
        guidance = {
            "kind": "USE_OWNED_CARD",
            "eyebrow": "다음 달 혜택 구간을 모두 준비했어요.",
            "title": "가까운 곳에서 잘 맞는 내 카드를 찾아볼까요?",
            "body": "지금 가진 카드로 받을 수 있는 혜택부터 함께 찾아볼게요.",
            "cta_label": "가까운 혜택 찾기",
            "href": "/workspace/map",
            "card_code": cards[0]["card_code"] if cards else None,
            "card_name": cards[0]["card_name"] if cards else None,
            "card_image_url": cards[0]["image_url"] if cards else None,
            "card_accent": cards[0]["accent"] if cards else None,
            "amount_krw": None,
        }
    return {"cards": cards, "guidance": guidance}


def build_briefing(
    *,
    persona: dict,
    navigator_state: dict,
    recent_replays: list[dict],
) -> dict:
    """홈에서 바로 실행할 행동과 보조 행동을 우선순위로 정한다."""

    primary = navigator_state["guidance"]
    latest = recent_replays[0] if recent_replays else None
    actions = [primary]
    if latest is not None:
        actions.append(
            {
                "kind": "REVIEW_REPLAY",
                "eyebrow": "여기에도 혜택이 숨어 있었어요",
                "title": (
                    f"{latest['merchant_name']}에서 "
                    f"{int(latest.get('missed_benefit_krw') or 0):,}원 더 받을 수 있었어요"
                ),
                "body": "다음에는 어떤 카드를 쓰면 좋을지 같이 살펴볼까요?",
                "cta_label": "숨은 혜택 보기",
                "href": f"/workspace/replay/{latest['id']}",
                "card_code": latest.get("top_card_code"),
                "amount_krw": latest.get("missed_benefit_krw"),
            }
        )
    actions.append(
        {
            "kind": "FIND_NEARBY",
            "eyebrow": "가까운 곳에는 뭐가 있을까요?",
            "title": "내 카드와 잘 맞는 매장을 찾아볼까요?",
            "body": "카페·편의점·마트처럼 자주 가는 곳부터 함께 찾아봐요.",
            "cta_label": "혜택 지도 펼치기",
            "href": "/workspace/map",
            "card_code": None,
            "amount_krw": None,
        }
    )
    return {
        "primary_action": primary,
        "actions": actions[:3],
        "customer_context": {
            "scenario_name": persona.get("scenario_name"),
            "owned_card_count": len(persona.get("owned_cards", [])),
        },
    }
