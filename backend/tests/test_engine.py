"""30종 정책 엔진의 실적·한도·제외·취소·결정성 경계를 검증하는 Golden Test."""

from __future__ import annotations

from datetime import date

import pytest

from app.domain.catalog import get_catalog
from app.domain.engine import BenefitEngine
from app.domain.types import TransactionContext


def cafe_transaction(**overrides) -> TransactionContext:
    values = {
        "merchant_name": "스타벅스 강남R점",
        "merchant_category": "cafe",
        "amount_krw": 20_000,
        "actual_reward_krw": 0,
        "payment_method": "OTHER_CARD",
        "previous_month_spend_krw": 450_000,
    }
    values.update(overrides)
    return TransactionContext(**values)


def test_catalog_contains_at_least_30_unique_kb_cards() -> None:
    catalog = get_catalog()
    assert len(catalog.cards) >= 30
    assert len({card.code for card in catalog.cards}) == len(catalog.cards)
    assert all(card.code.startswith("KB-") for card in catalog.cards)
    assert sum(card.card_type == "CREDIT" for card in catalog.cards) >= 20
    assert sum(card.card_type == "CHECK" for card in catalog.cards) >= 10


def test_demo_cafe_replay_returns_nori2_and_two_thousand_won() -> None:
    results = BenefitEngine(get_catalog()).rank(cafe_transaction())
    assert results[0].card_code == "KB-NORI2-KBPAY"
    assert results[0].expected_benefit_krw == 2_000
    assert results[0].missed_benefit_krw == 2_000
    assert results[0].annual_fee_krw == 0


def test_actual_reward_is_never_inferred() -> None:
    results = BenefitEngine(get_catalog()).rank(cafe_transaction(actual_reward_krw=None))
    assert all(result.missed_benefit_krw is None for result in results)
    assert all("COMPARISON_UNAVAILABLE" in result.reason_codes for result in results)


def test_performance_and_cap_are_applied() -> None:
    engine = BenefitEngine(get_catalog())
    no_performance = engine.evaluate_card(
        get_catalog().by_code["KB-NORI2-KBPAY"],
        cafe_transaction(
            merchant_name="구글플레이",
            merchant_category="app_store",
            previous_month_spend_krw=100_000,
        ),
    )
    exhausted = engine.evaluate_card(
        get_catalog().by_code["KB-NORI2-KBPAY"],
        cafe_transaction(cap_used_by_rule={"nori2-cafe": 3_000}),
    )
    assert no_performance.expected_benefit_krw == 0
    assert exhausted.expected_benefit_krw == 0
    assert any(trace.reason == "전월 이용실적 미달" for trace in no_performance.traces)


def test_rank_applies_monthly_cap_to_each_card_separately() -> None:
    results = BenefitEngine(get_catalog()).rank(
        cafe_transaction(),
        cap_used_by_card_rule={"KB-NORI2-KBPAY": {"nori2-cafe": 3_000}},
    )
    nori2 = next(item for item in results if item.card_code == "KB-NORI2-KBPAY")

    assert nori2.expected_benefit_krw == 0


def test_rank_uses_card_specific_previous_month_spend() -> None:
    results = BenefitEngine(get_catalog()).rank(
        cafe_transaction(
            merchant_name="구글플레이",
            merchant_category="app_store",
        ),
        previous_month_spend_by_card={"KB-NORI2-KBPAY": 100_000},
    )
    nori2 = next(item for item in results if item.card_code == "KB-NORI2-KBPAY")

    assert nori2.expected_benefit_krw == 0


def test_nori2_kbpay_addon_stacks_with_primary_benefit() -> None:
    result = BenefitEngine(get_catalog()).evaluate_card(
        get_catalog().by_code["KB-NORI2-KBPAY"],
        cafe_transaction(payment_method="KB_PAY"),
    )
    assert result.expected_benefit_krw == 2_400
    assert {trace.rule_id for trace in result.traces if trace.outcome == "APPLIED"} == {
        "nori2-cafe",
        "nori2-kbpay",
    }


def test_goodday_changes_benefits_at_the_600k_performance_boundary() -> None:
    engine = BenefitEngine(get_catalog())
    card = get_catalog().by_code["KB-GOODDAY"]
    below = engine.evaluate_card(
        card,
        cafe_transaction(
            merchant_name="이마트",
            merchant_category="grocery",
            previous_month_spend_krw=599_999,
        ),
    )
    reached = engine.evaluate_card(
        card,
        cafe_transaction(
            merchant_name="이마트",
            merchant_category="grocery",
            previous_month_spend_krw=600_000,
        ),
    )

    assert below.expected_benefit_krw == 0
    assert reached.expected_benefit_krw == 2_000
    assert any(trace.reason == "전월 이용실적 미달" for trace in below.traces)
    assert any(
        trace.rule_id == "goodday-life" and trace.outcome == "APPLIED"
        for trace in reached.traces
    )


def test_annual_projection_is_capped_and_application_gate_requires_long_term_value() -> None:
    result = BenefitEngine(get_catalog()).evaluate_card(
        get_catalog().by_code["KB-NORI2-KBPAY"],
        cafe_transaction(),
    )
    assert result.annual_net_benefit_krw == 36_000
    assert result.intelligence.score >= 70
    assert result.intelligence.ready_for_application is True
    assert sum(signal.weight for signal in result.intelligence.signals) == 100
    assert len(result.intelligence.signals) == 4
    assert sum(signal.weighted_points for signal in result.intelligence.signals) == (
        result.intelligence.score
    )
    assert all(signal.normalization for signal in result.intelligence.signals)


def test_calculation_confidence_measures_available_evidence() -> None:
    engine = BenefitEngine(get_catalog())
    card = get_catalog().by_code["KB-NORI2-KBPAY"]

    complete = engine.evaluate_card(card, cafe_transaction(actual_reward_krw=0))
    missing_reward = engine.evaluate_card(
        card,
        cafe_transaction(actual_reward_krw=None),
    )

    assert complete.confidence == 100
    assert "실제 받은 혜택" in complete.confidence_evidence
    assert "미확인" not in complete.confidence_evidence
    assert missing_reward.confidence == 80
    assert "미확인: 실제 받은 혜택" in missing_reward.confidence_evidence


def test_persisted_intelligence_snapshot_does_not_drift() -> None:
    result = BenefitEngine(get_catalog()).evaluate_card(
        get_catalog().by_code["KB-NORI2-KBPAY"],
        cafe_transaction(),
    )
    snapshot = result.intelligence
    restored = result.model_copy(
        update={
            "annual_net_benefit_krw": 0,
            "expected_benefit_krw": 0,
            "confidence": 0,
            "intelligence_snapshot": snapshot,
        }
    )

    assert restored.intelligence == snapshot
    assert restored.intelligence.algorithm_version == "benefit-fit-2026.08.02.2"


def test_explainable_score_never_changes_the_calculated_amount() -> None:
    result = BenefitEngine(get_catalog()).evaluate_card(
        get_catalog().by_code["KB-NORI2-KBPAY"],
        cafe_transaction(),
    )
    before = result.expected_benefit_krw
    _ = result.intelligence.model_dump(mode="json")
    assert result.expected_benefit_krw == before == 2_000


def test_calculation_hash_is_reproducible() -> None:
    engine = BenefitEngine(get_catalog())
    tx = cafe_transaction()
    first = engine.rank(tx)
    second = engine.rank(tx)
    assert engine.calculation_hash(tx, first) == engine.calculation_hash(tx, second)


def test_missed_benefit_cannot_be_negative() -> None:
    results = BenefitEngine(get_catalog()).rank(cafe_transaction(actual_reward_krw=9_999))
    assert all((result.missed_benefit_krw or 0) >= 0 for result in results)


@pytest.mark.parametrize("card", get_catalog().cards, ids=lambda card: card.code)
def test_each_of_30_cards_has_an_executable_golden_path(card) -> None:
    rule = card.rules[0]
    category = next(
        (value for value in rule.categories if value != "all"),
        "cafe",
    )
    payment_method = (
        "KB_PAY"
        if rule.requires_kbpay
        else (rule.payment_methods[0] if rule.payment_methods else "OTHER_CARD")
    )
    tx = TransactionContext(
        merchant_name=rule.merchant_names[0] if rule.merchant_names else "골든 가맹점",
        merchant_category=category,
        amount_krw=max(20_000, rule.minimum_amount_krw),
        actual_reward_krw=0,
        payment_method=payment_method,
        previous_month_spend_krw=max(1_000_000, rule.minimum_previous_spend_krw),
    )
    result = BenefitEngine(get_catalog()).evaluate_card(card, tx)
    assert result.expected_benefit_krw > 0
    assert any(trace.outcome == "APPLIED" for trace in result.traces)
    assert result.policy_version.startswith("2026-07-29.")
    assert len(card.source_sha256) == 64
    assert date.fromisoformat(card.effective_from) == date(2026, 7, 29)


@pytest.mark.parametrize("card", get_catalog().cards, ids=lambda card: card.code)
def test_each_of_30_cards_blocks_its_benefit_exclusions(card) -> None:
    excluded_category = card.benefit_exclusions[0]
    result = BenefitEngine(get_catalog()).evaluate_card(
        card,
        TransactionContext(
            merchant_name="제외대상 가맹점",
            merchant_category=excluded_category,
            amount_krw=100_000,
            actual_reward_krw=0,
            payment_method="KB_PAY",
            previous_month_spend_krw=2_000_000,
        ),
    )
    assert result.expected_benefit_krw == 0
    assert all(trace.outcome == "EXCLUDED" for trace in result.traces)


def test_benefit_and_performance_exclusions_are_evaluated_separately() -> None:
    card = get_catalog().by_code["KB-BIZ-PRIME"]
    result = BenefitEngine(get_catalog()).evaluate_card(
        card,
        TransactionContext(
            merchant_name="국민건강보험공단",
            merchant_category="social_insurance",
            amount_krw=100_000,
            actual_reward_krw=0,
            payment_method="KB_CARD",
            previous_month_spend_krw=1_000_000,
        ),
    )

    assert "social_insurance" in card.performance_exclusions
    assert "social_insurance" not in card.benefit_exclusions
    assert result.expected_benefit_krw == 10_000


@pytest.mark.parametrize(
    ("card", "rule"),
    [
        (card, rule)
        for card in get_catalog().cards
        for rule in card.rules
        if rule.monthly_cap_krw > 0
    ],
    ids=lambda value: getattr(value, "code", getattr(value, "id", "case")),
)
def test_benefit_caps_are_never_exceeded(card, rule) -> None:
    category = next(
        (value for value in rule.categories if value != "all"),
        "cafe",
    )
    result = BenefitEngine(get_catalog()).evaluate_card(
        card,
        TransactionContext(
            merchant_name=rule.merchant_names[0] if rule.merchant_names else "한도 가맹점",
            merchant_category=category,
            amount_krw=max(1_000_000, rule.minimum_amount_krw),
            actual_reward_krw=0,
            payment_method=(
                "KB_PAY"
                if rule.requires_kbpay
                else (rule.payment_methods[0] if rule.payment_methods else "OTHER_CARD")
            ),
            previous_month_spend_krw=max(2_000_000, rule.minimum_previous_spend_krw),
            cap_used_by_rule={rule.id: rule.monthly_cap_krw},
        ),
    )
    trace = next(item for item in result.traces if item.rule_id == rule.id)
    assert trace.applied_benefit_krw == 0
    assert trace.cap_after_krw == 0
