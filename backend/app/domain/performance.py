"""카드 정책의 전월실적 규칙을 고객이 이해할 수 있는 구간으로 정규화한다.

혜택 규칙은 각자 최소·최대 실적을 갖지만 화면과 다음 행동은 카드 단위 구간이
필요하다. 이 모듈은 정책 원문 값을 바꾸지 않고 구간 경계, 현재 적용 혜택,
다음 구간까지의 금액만 결정론적으로 계산한다.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.domain.types import BenefitRule, CardPolicy


@dataclass(frozen=True)
class PerformanceTier:
    """한 실적 경계에서 적용되는 혜택과 새로 열리는 혜택."""

    threshold_krw: int
    benefit_rule_ids: tuple[str, ...]
    benefit_labels: tuple[str, ...]
    unlocked_benefit_labels: tuple[str, ...]


@dataclass(frozen=True)
class PerformanceState:
    """특정 이용금액이 카드의 어느 실적 구간에 놓이는지 나타낸 결과."""

    qualifying_spend_krw: int
    current_tier_spend_krw: int
    next_tier_spend_krw: int | None
    highest_tier_spend_krw: int
    remaining_to_next_tier_krw: int
    progress_to_next_tier_percent: int
    base_tier_met: bool
    all_tiers_met: bool
    current_benefit_labels: tuple[str, ...]
    next_tier_benefit_labels: tuple[str, ...]


def _unique(values: list[str]) -> tuple[str, ...]:
    """정책 선언 순서를 유지하면서 중복 문구만 제거한다."""

    return tuple(dict.fromkeys(values))


def _rule_is_active(rule: BenefitRule, spend_krw: int) -> bool:
    if spend_krw < rule.minimum_previous_spend_krw:
        return False
    return (
        rule.maximum_previous_spend_krw is None
        or spend_krw <= rule.maximum_previous_spend_krw
    )


def build_performance_tiers(card: CardPolicy) -> tuple[PerformanceTier, ...]:
    """카드 규칙의 양수 실적 경계를 오름차순 구간으로 만든다.

    0원 규칙은 기본 혜택이므로 별도 구간을 만들지 않는다. 각 구간의
    ``benefit_labels``에는 그 금액에서 실제 활성화되는 기본·누적 혜택을,
    ``unlocked_benefit_labels``에는 해당 경계에서 새로 열리는 혜택만 담는다.
    """

    thresholds = sorted(
        {
            rule.minimum_previous_spend_krw
            for rule in card.rules
            if rule.minimum_previous_spend_krw > 0
        }
    )
    tiers: list[PerformanceTier] = []
    for threshold in thresholds:
        active_rules = [rule for rule in card.rules if _rule_is_active(rule, threshold)]
        unlocked_rules = [
            rule
            for rule in card.rules
            if rule.minimum_previous_spend_krw == threshold
        ]
        tiers.append(
            PerformanceTier(
                threshold_krw=threshold,
                benefit_rule_ids=tuple(rule.id for rule in active_rules),
                benefit_labels=_unique([rule.label for rule in active_rules]),
                unlocked_benefit_labels=_unique(
                    [rule.label for rule in unlocked_rules]
                ),
            )
        )
    return tuple(tiers)


def resolve_performance_state(
    card: CardPolicy,
    spend_krw: int,
) -> PerformanceState:
    """원 단위 이용금액을 현재·다음 실적 구간과 진행률로 해석한다."""

    qualifying_spend = max(0, int(spend_krw))
    tiers = build_performance_tiers(card)
    achieved = [tier for tier in tiers if qualifying_spend >= tier.threshold_krw]
    next_tier = next(
        (tier for tier in tiers if qualifying_spend < tier.threshold_krw),
        None,
    )
    current_threshold = achieved[-1].threshold_krw if achieved else 0
    highest_threshold = tiers[-1].threshold_krw if tiers else 0
    remaining = (
        max(0, next_tier.threshold_krw - qualifying_spend)
        if next_tier is not None
        else 0
    )
    if next_tier is None:
        progress = 100
    else:
        interval = max(1, next_tier.threshold_krw - current_threshold)
        progressed = max(0, qualifying_spend - current_threshold)
        progress = min(100, progressed * 100 // interval)

    active_labels = _unique(
        [rule.label for rule in card.rules if _rule_is_active(rule, qualifying_spend)]
    )
    return PerformanceState(
        qualifying_spend_krw=qualifying_spend,
        current_tier_spend_krw=current_threshold,
        next_tier_spend_krw=(
            next_tier.threshold_krw if next_tier is not None else None
        ),
        highest_tier_spend_krw=highest_threshold,
        remaining_to_next_tier_krw=remaining,
        progress_to_next_tier_percent=progress,
        base_tier_met=not tiers or bool(achieved),
        all_tiers_met=next_tier is None,
        current_benefit_labels=active_labels,
        next_tier_benefit_labels=(
            next_tier.unlocked_benefit_labels if next_tier is not None else ()
        ),
    )
