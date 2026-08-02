"""금융 계산의 핵심 불변조건이 ORM 스키마에도 선언됐는지 확인한다."""

from sqlalchemy import CheckConstraint, UniqueConstraint

from app.infrastructure.models import (
    BenefitCalculationEntry,
    BenefitCalculationRun,
    CardPolicyVersion,
    CardProduct,
    OutboxMessage,
    PaymentTransactionEvent,
)


def _constraint_names(model: type) -> set[str]:
    return {
        str(constraint.name)
        for constraint in model.__table__.constraints
        if constraint.name
    }


def test_core_models_publish_named_integrity_constraints() -> None:
    assert {
        "ck_card_product_type",
        "ck_card_product_annual_fee_nonnegative",
    } <= _constraint_names(CardProduct)
    assert {
        "ck_card_policy_effective_range",
        "ck_card_policy_system_range",
    } <= _constraint_names(CardPolicyVersion)
    assert {
        "ck_payment_event_type",
        "ck_payment_amount_nonzero",
        "ck_payment_reward_nonnegative",
        "ck_payment_reversal_reference",
    } <= _constraint_names(PaymentTransactionEvent)
    assert "uq_calculation_event_run_number" in _constraint_names(
        BenefitCalculationRun
    )
    assert "ck_calculation_confidence_range" in _constraint_names(
        BenefitCalculationEntry
    )
    assert {
        "ck_outbox_status",
        "ck_outbox_attempt_nonnegative",
    } <= _constraint_names(OutboxMessage)


def test_constraint_types_are_explicit() -> None:
    run_constraints = BenefitCalculationRun.__table__.constraints
    assert any(
        isinstance(item, UniqueConstraint)
        and item.name == "uq_calculation_event_run_number"
        for item in run_constraints
    )
    assert any(
        isinstance(item, CheckConstraint)
        and item.name == "ck_calculation_run_number_positive"
        for item in run_constraints
    )


def test_calculation_entry_requires_an_xai_snapshot_container() -> None:
    snapshot = BenefitCalculationEntry.__table__.c.intelligence_snapshot

    assert snapshot.nullable is False
    assert snapshot.default is not None
