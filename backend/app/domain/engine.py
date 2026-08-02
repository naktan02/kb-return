"""KB국민카드 정책을 외부 상태 없이 재현하는 결정론적 혜택 계산기.

동일한 거래·정책 스냅샷에는 동일한 후보 순위와 계산 해시를 반환한다. 금액 계산은
``Decimal``과 원 단위 정수만 사용하고, LLM이나 네트워크 호출은 이 계층에 들어오지
않는다.
"""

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
    """규칙 하나의 적용 금액과 고객에게 설명할 판정 흔적."""

    benefit_krw: int
    trace: RuleTrace


class BenefitEngine:
    """정책 스냅샷만으로 동작하는 순수 혜택 계산기.

    외부 서비스나 현재 시각을 참조하지 않고 이진 부동소수점도 사용하지 않는다.
    같은 중복적용 그룹의 규칙은 가장 큰 한 건만 채택하여 기본 할인과 특별 할인이
    이중으로 더해지는 일을 막는다.
    """

    def __init__(self, catalog: PolicyCatalog) -> None:
        self.catalog = catalog

    @staticmethod
    def _calculation_confidence(
        card: CardPolicy,
        tx: TransactionContext,
    ) -> tuple[int, str]:
        """계산에 사용한 근거의 완결성을 점수와 문장으로 함께 반환한다.

        이 값은 AI 모델의 확률이 아니다. 정책 출처, 거래 식별정보, 실제 수혜액,
        전월 실적, 월 한도 사용액을 계산 시점에 확인했는지를 고정 가중치로 평가한다.
        누락된 근거는 점수에서 제외하므로 화면에서도 같은 이유를 재현할 수 있다.
        """

        checks = (
            (
                30,
                bool(
                    card.policy_version
                    and card.source_url.startswith("https://")
                    and len(card.source_sha256) == 64
                ),
                "정책 출처",
            ),
            (
                25,
                bool(
                    tx.merchant_name
                    and tx.merchant_category
                    and tx.amount_krw >= 0
                    and tx.payment_method
                ),
                "거래 정보",
            ),
            (20, tx.actual_reward_krw is not None, "실제 받은 혜택"),
            (15, tx.previous_month_spend_krw >= 0, "전월 실적"),
            (10, tx.cap_used_by_rule is not None, "월 한도 사용액"),
        )
        confirmed = [label for weight, passed, label in checks if passed]
        missing = [label for weight, passed, label in checks if not passed]
        score = sum(weight for weight, passed, label in checks if passed)
        evidence = f"확인: {', '.join(confirmed)}"
        if missing:
            evidence += f" · 미확인: {', '.join(missing)}"
        return score, evidence

    @staticmethod
    def _matches(rule: BenefitRule, tx: TransactionContext) -> tuple[bool, str]:
        """금액을 계산하기 전에 정책 조건을 빠른 실패 순서로 판정한다.

        제외업종처럼 명백한 차단 조건을 먼저 확인하고, 업종·가맹점·결제수단·금액·
        전월실적 순으로 내려간다. 첫 실패 사유는 그대로 설명 화면에 노출된다.
        """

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
        """규칙 하나를 평가하고 한도 적용 전후 값을 포함한 흔적을 만든다."""

        matched, reason = BenefitEngine._matches(rule, tx)
        # 이미 사용한 한도는 거래 컨텍스트가 전달한다. 음수 잔여한도가 계산으로
        # 번지지 않도록 0에서 막고, 미적용 규칙에도 동일한 기준값을 남긴다.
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

        # rate_bps는 1% = 100으로 저장한다. Decimal로 곱한 뒤 원 단위에서
        # 내림하여 실행 환경에 따른 반올림 차이를 없앤다.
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
        """거래 한 건에 카드 한 종의 모든 규칙을 적용한다."""

        # 혜택 제공 제외와 다음 달 실적 제외는 서로 다른 약관 조건이다. 혜택 계산은
        # benefit_exclusions만 사용하고 실적 산입 여부는 호출 계층이 별도로 판정한다.
        # 원본 정책 객체는 스냅샷이므로 model_copy로만 확장한다.
        evaluations = [
            self._calculate_rule(
                rule.model_copy(
                    update={
                        "excluded_categories": list(
                            set(rule.excluded_categories) | set(card.benefit_exclusions)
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
        # 서로 다른 stack_group은 더할 수 있지만 같은 그룹은 가장 큰 규칙만
        # 적용한다. 결과가 같은 경우 선언 순서를 유지해 해시가 흔들리지 않는다.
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
        # 실제 수혜액이 없는 거래는 0원으로 추정하지 않는다. None을 유지해야
        # 화면에서 '비교 불가'로 구분되고 과장된 놓친 혜택이 생성되지 않는다.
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
        # 연간값은 정밀한 미래 예측이 아니라 신규 발급 후보의 보조 정렬값이다.
        # 월 한도를 먼저 적용한 뒤 12개월 혜택에서 연회비를 차감한다.
        annual_net = max(
            0,
            projected_monthly_benefit * 12 - card.annual_fee_krw,
        )
        confidence, confidence_evidence = self._calculation_confidence(card, tx)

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
            confidence=confidence,
            confidence_evidence=confidence_evidence,
            policy_version=card.policy_version,
            source_url=card.source_url,
            traces=traces,
            reason_codes=reason_codes,
            accent=card.accent,
            tags=card.tags,
        )

    def rank(
        self,
        tx: TransactionContext,
        cap_used_by_card_rule: dict[str, dict[str, int]] | None = None,
        previous_month_spend_by_card: dict[str, int] | None = None,
    ) -> list[CandidateResult]:
        """발급 가능한 KB국민카드만 계산해 고객 가치 순서로 정렬한다."""

        cap_usage = cap_used_by_card_rule or {}
        performance_spend = previous_month_spend_by_card or {}
        candidates = [
            self.evaluate_card(
                card,
                tx.model_copy(
                    update={
                        "cap_used_by_rule": cap_usage.get(card.code, {}),
                        "previous_month_spend_krw": performance_spend.get(
                            card.code, tx.previous_month_spend_krw
                        ),
                    }
                ),
            )
            for card in self.catalog.cards
            if card.recommendation_eligible
        ]
        return sorted(
            candidates,
            # 우선순위: 이번 거래의 추가 혜택 → 낮은 연회비 → 연간 순혜택 →
            # 신뢰도 → 카드 코드. 마지막 카드 코드는 완전 동률에서도 정렬과
            # 결과 해시를 재현하기 위한 안정화 키다.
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
        """입력·결과를 정규 직렬화해 재계산 비교용 SHA-256을 만든다."""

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
