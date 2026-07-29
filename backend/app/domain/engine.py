from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from decimal import ROUND_DOWN, Decimal

from app.domain.catalog import PolicyCatalog
from app.domain.types import (
    BenefitRule,
    CandidateResult,
    CardPolicy,
    RuleTrace,
    TransactionContext,
)

CATEGORY_MONTHLY_FREQUENCY = {
    "cafe": 12,
    "convenience": 10,
    "food": 8,
    "delivery": 5,
    "online_shopping": 4,
    "transit": 20,
    "telecom": 1,
    "subscription": 3,
    "overseas": 1,
    "travel": 1,
    "sports": 4,
    "healthcare": 2,
}


@dataclass(frozen=True)
class Evaluation:
    benefit_krw: int
    trace: RuleTrace


class BenefitEngine:
    """Pure deterministic benefit calculator.

    The engine never calls external services and never uses binary floating point.
    A card's mutually-exclusive rules are evaluated and the highest eligible benefit
    is selected, which prevents base/special discount double counting.
    """

    def __init__(self, catalog: PolicyCatalog) -> None:
        self.catalog = catalog

    @staticmethod
    def _matches(rule: BenefitRule, tx: TransactionContext) -> tuple[bool, str]:
        if tx.merchant_category in rule.excluded_categories:
            return False, "혜택 제외 업종"
        if (
            rule.categories
            and "all" not in rule.categories
            and tx.merchant_category not in rule.categories
        ):
            return False, "대상 업종 불일치"
        if rule.merchant_names:
            normalized = tx.merchant_name.casefold()
            if not any(name.casefold() in normalized for name in rule.merchant_names):
                return False, "대상 가맹점 불일치"
        if rule.payment_methods and tx.payment_method not in rule.payment_methods:
            return False, "지정 결제수단 미사용"
        if rule.requires_kbpay and tx.payment_method != "KB_PAY":
            return False, "KB Pay 결제조건 미충족"
        if tx.amount_krw < rule.minimum_amount_krw:
            return False, "건당 최소 이용금액 미달"
        if tx.previous_month_spend_krw < rule.minimum_previous_spend_krw:
            return False, "전월 이용실적 미달"
        if (
            rule.maximum_previous_spend_krw is not None
            and tx.previous_month_spend_krw > rule.maximum_previous_spend_krw
        ):
            return False, "적용 실적구간 초과"
        return True, "적용 가능"

    @staticmethod
    def _calculate_rule(rule: BenefitRule, tx: TransactionContext) -> Evaluation:
        matched, reason = BenefitEngine._matches(rule, tx)
        cap_before = max(
            0,
            rule.monthly_cap_krw - tx.cap_used_by_rule.get(rule.id, 0),
        )
        if not matched:
            return Evaluation(
                0,
                RuleTrace(
                    rule_id=rule.id,
                    label=rule.label,
                    outcome="EXCLUDED",
                    reason=reason,
                    cap_before_krw=cap_before,
                    cap_after_krw=cap_before,
                ),
            )

        variable = (Decimal(tx.amount_krw) * Decimal(rule.rate_bps) / Decimal(10_000)).quantize(
            Decimal("1"), rounding=ROUND_DOWN
        )
        raw_benefit = int(variable) + rule.fixed_krw
        applied = min(raw_benefit, cap_before) if rule.monthly_cap_krw else raw_benefit
        return Evaluation(
            max(applied, 0),
            RuleTrace(
                rule_id=rule.id,
                label=rule.label,
                outcome="APPLIED" if applied > 0 else "NO_BENEFIT",
                reason="이용 조건 충족" if applied > 0 else "적용되는 혜택 없음",
                raw_benefit_krw=raw_benefit,
                applied_benefit_krw=max(applied, 0),
                cap_before_krw=cap_before,
                cap_after_krw=max(0, cap_before - max(applied, 0)),
            ),
        )

    def evaluate_card(self, card: CardPolicy, tx: TransactionContext) -> CandidateResult:
        evaluations = [
            self._calculate_rule(
                rule.model_copy(
                    update={
                        "excluded_categories": list(
                            set(rule.excluded_categories) | set(card.performance_exclusions)
                        )
                    }
                ),
                tx,
            )
            for rule in card.rules
        ]
        grouped: dict[str, list[tuple[int, Evaluation]]] = {}
        for index, evaluation in enumerate(evaluations):
            grouped.setdefault(card.rules[index].stack_group, []).append((index, evaluation))
        winning_indexes = {
            max(group, key=lambda item: item[1].benefit_krw)[0] for group in grouped.values()
        }
        expected = sum(evaluations[index].benefit_krw for index in winning_indexes)
        traces: list[RuleTrace] = []
        for index, evaluation in enumerate(evaluations):
            if index in winning_indexes or evaluation.benefit_krw == 0:
                traces.append(evaluation.trace)
                continue
            traces.append(
                evaluation.trace.model_copy(
                    update={
                        "outcome": "SUPERSEDED",
                        "reason": "동일 혜택그룹의 더 큰 혜택을 적용",
                        "applied_benefit_krw": 0,
                        "cap_after_krw": evaluation.trace.cap_before_krw,
                    }
                )
            )
        actual = tx.actual_reward_krw
        missed = None if actual is None else max(0, expected - actual)
        frequency = CATEGORY_MONTHLY_FREQUENCY.get(tx.merchant_category, 4)
        projected_monthly_benefit = 0
        for group in grouped.values():
            projected_group_values: list[int] = []
            for index, evaluation in group:
                if evaluation.trace.outcome == "EXCLUDED":
                    projected_group_values.append(0)
                    continue
                projected = evaluation.trace.raw_benefit_krw * frequency
                monthly_cap = card.rules[index].monthly_cap_krw
                if monthly_cap:
                    projected = min(projected, monthly_cap)
                projected_group_values.append(max(0, projected))
            projected_monthly_benefit += max(projected_group_values, default=0)
        annual_net = max(
            0,
            projected_monthly_benefit * 12 - card.annual_fee_krw,
        )

        reason_codes: list[str] = []
        if expected:
            reason_codes.append("POLICY_MATCHED")
        if actual is None:
            reason_codes.append("COMPARISON_UNAVAILABLE")
        elif missed and missed > 0:
            reason_codes.append("MISSED_BENEFIT")
        if tx.previous_month_spend_krw:
            reason_codes.append("PREVIOUS_PERFORMANCE_APPLIED")
        if card.annual_fee_krw == 0:
            reason_codes.append("NO_ANNUAL_FEE")
        if annual_net > 0:
            reason_codes.append("LONG_TERM_CUSTOMER_VALUE")

        return CandidateResult(
            card_code=card.code,
            card_name=card.name,
            card_type=card.card_type,
            expected_benefit_krw=expected,
            actual_reward_krw=actual,
            missed_benefit_krw=missed,
            annual_net_benefit_krw=annual_net,
            annual_fee_krw=card.annual_fee_krw,
            confidence=98 if expected else 74,
            policy_version=card.policy_version,
            source_url=card.source_url,
            traces=traces,
            reason_codes=reason_codes,
            accent=card.accent,
            tags=card.tags,
        )

    def rank(self, tx: TransactionContext) -> list[CandidateResult]:
        candidates = [
            self.evaluate_card(card, tx)
            for card in self.catalog.cards
            if card.recommendation_eligible
        ]
        return sorted(
            candidates,
            key=lambda item: (
                item.missed_benefit_krw if item.missed_benefit_krw is not None else -1,
                -item.annual_fee_krw,
                item.annual_net_benefit_krw,
                item.confidence,
                item.card_code,
            ),
            reverse=True,
        )

    def calculation_hash(
        self, tx: TransactionContext, candidates: list[CandidateResult]
    ) -> tuple[str, str]:
        input_payload = {
            "transaction": tx.model_dump(mode="json"),
            "policy_snapshot": self.catalog.snapshot_id,
        }
        output_payload = [candidate.model_dump(mode="json") for candidate in candidates]
        input_hash = hashlib.sha256(
            json.dumps(input_payload, sort_keys=True, ensure_ascii=False).encode()
        ).hexdigest()
        output_hash = hashlib.sha256(
            json.dumps(output_payload, sort_keys=True, ensure_ascii=False).encode()
        ).hexdigest()
        return input_hash, output_hash
