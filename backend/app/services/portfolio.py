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
from app.domain.product_catalog import get_product_catalog
from app.infrastructure.models import (
    BenefitCalculationEntry,
    BenefitCalculationRun,
    PaymentTransactionEvent,
)
from app.services.calculations import month_window, previous_month_spend_by_card_from_ledger

# 합성 세션의 월중 진행 상태다. 실 연계에서는 카드 승인 월간 투영으로 교체되며
# 아래 서비스 계약과 화면 응답은 그대로 유지된다.
SCENARIO_SPEND_STATE: dict[str, dict[str, int]] = {
    "young_professional": {
        "KB-MY-WISH": 382_000,
        "KB-NORI2-KBPAY": 214_000,
    },
    "family_manager": {
        "KB-WISH-TOGETHER": 755_000,
        "KB-GOODDAY": 278_000,
    },
    "global_nomad": {
        "KB-WISH-TRAVEL": 740_000,
        "KB-TRAVELERS-SPECIAL": 186_000,
    },
    "active_local": {
        "KB-OUR-NEIGHBORHOOD": 164_000,
        "KB-GOODDAY": 278_000,
    },
}


def _performance_target(card_code: str, catalog: PolicyCatalog) -> int:
    policy = catalog.by_code[card_code]
    positive_targets = [
        rule.minimum_previous_spend_krw
        for rule in policy.rules
        if rule.minimum_previous_spend_krw > 0
    ]
    return min(positive_targets, default=300_000)


def _stable_usage(card_code: str, rule_id: str, cap_krw: int) -> int:
    """같은 세션 화면에서 흔들리지 않는 혜택 사용액을 만든다."""

    digest = hashlib.sha256(f"{card_code}:{rule_id}".encode()).digest()
    percentage = 35 + digest[0] % 51
    return cap_krw * percentage // 100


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
        target = _performance_target(card_code, catalog)
        current = int(
            spend_state.get(
                card_code,
                max(0, fallback_spend * (58 - index * 8) // 100),
            )
        )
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
                }
            )
            if len(meters) == 3:
                break
        remaining = max(0, target - current)
        cards.append(
            {
                "card_code": card_code,
                "card_name": policy.name,
                "previous_month_spend_krw": int(
                    persona.get("previous_month_spend_krw") or current
                ),
                "current_month_spend_krw": current,
                "next_tier_spend_krw": target,
                "remaining_to_tier_krw": remaining,
                "performance_met": remaining == 0,
                "capture_rate": min(100, current * 100 // max(1, target)),
                "accent": policy.accent,
                "image_url": (
                    product_profiles[card_code].image_url
                    if card_code in product_profiles
                    else None
                ),
                "meters": meters,
            }
        )

    incomplete = [card for card in cards if not card["performance_met"]]
    incomplete.sort(key=lambda card: card["remaining_to_tier_krw"])
    if incomplete:
        nearest = incomplete[0]
        guidance = {
            "kind": "COMPLETE_PERFORMANCE",
            "eyebrow": "다음 달 혜택도 챙겨 볼까요?",
            "title": (
                f"{nearest['card_name']}에 "
                f"{nearest['remaining_to_tier_krw']:,}원만큼 더 이용해 볼까요?"
            ),
            "body": "조금만 더 이용하면 다음 달에도 혜택을 받을 수 있어요.",
            "cta_label": "얼마나 남았는지 보기",
            "href": "/workspace/navigator",
            "card_code": nearest["card_code"],
            "amount_krw": nearest["remaining_to_tier_krw"],
        }
    else:
        guidance = {
            "kind": "USE_OWNED_CARD",
            "eyebrow": "오늘은 어떤 카드를 써 볼까요?",
            "title": "가까운 곳에서 잘 맞는 내 카드를 찾아볼까요?",
            "body": "지금 가진 카드로 받을 수 있는 혜택부터 함께 찾아볼게요.",
            "cta_label": "가까운 혜택 만나기",
            "href": "/workspace/map",
            "card_code": cards[0]["card_code"] if cards else None,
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
            PaymentTransactionEvent.amount_krw,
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
            PaymentTransactionEvent.occurred_at >= month_start,
            PaymentTransactionEvent.occurred_at < next_month,
        )
    )

    current_spend = {card_code: 0 for card_code in owned_codes}
    used_by_rule = {card_code: {} for card_code in owned_codes}
    for card_code, amount_krw, traces in rows.all():
        code = str(card_code)
        current_spend[code] += int(amount_krw)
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
    product_profiles = get_product_catalog().by_code
    cards: list[dict] = []
    for card_code in owned_codes:
        policy = catalog.by_code[card_code]
        target = _performance_target(card_code, catalog)
        previous = previous_spend.get(card_code, 0)
        meters = [
            {
                "rule_id": rule.id,
                "label": rule.label,
                "used_krw": used_by_rule[card_code].get(rule.id, 0),
                "cap_krw": rule.monthly_cap_krw,
            }
            for rule in policy.rules
            if rule.monthly_cap_krw > 0
        ]
        cards.append(
            {
                "card_code": card_code,
                "card_name": policy.name,
                "previous_month_spend_krw": previous,
                "current_month_spend_krw": current_spend[card_code],
                "next_tier_spend_krw": target,
                "remaining_to_tier_krw": max(0, target - previous),
                "performance_met": previous >= target,
                "capture_rate": min(100, previous * 100 // max(1, target)),
                "accent": policy.accent,
                "image_url": (
                    product_profiles[card_code].image_url
                    if card_code in product_profiles
                    else None
                ),
                "meters": meters,
            }
        )

    incomplete = sorted(
        (card for card in cards if not card["performance_met"]),
        key=lambda card: card["remaining_to_tier_krw"],
    )
    if incomplete:
        nearest = incomplete[0]
        guidance = {
            "kind": "COMPLETE_PERFORMANCE",
            "eyebrow": "다음 달 혜택을 채워 볼까요?",
            "title": f"{nearest['card_name']}에 {nearest['remaining_to_tier_krw']:,}원만 더",
            "body": "전월 실적을 채우면 다음 달 혜택을 받을 수 있어요.",
            "cta_label": "카드 혜택 확인하기",
            "href": "/workspace/navigator",
            "card_code": nearest["card_code"],
            "amount_krw": nearest["remaining_to_tier_krw"],
        }
    else:
        guidance = {
            "kind": "USE_OWNED_CARD",
            "eyebrow": "이번 달 혜택 한도를 확인해 볼까요?",
            "title": "카드별 남은 혜택을 보고 결제해 보세요.",
            "body": "실제 사용한 결제를 기준으로 혜택별 잔여 한도를 계산했어요.",
            "cta_label": "가까운 혜택 찾기",
            "href": "/workspace/map",
            "card_code": cards[0]["card_code"] if cards else None,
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
