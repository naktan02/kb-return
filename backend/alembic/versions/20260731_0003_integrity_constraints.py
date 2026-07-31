"""거래·정책·계산·Outbox의 핵심 정합성을 DB 제약으로 고정한다."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "20260731_0003"
down_revision = "20260729_0002"
branch_labels = None
depends_on = None


CHECK_CONSTRAINTS = {
    "card_products": (
        ("ck_card_product_type", "card_type IN ('CREDIT', 'CHECK')"),
        ("ck_card_product_annual_fee_nonnegative", "annual_fee_krw >= 0"),
    ),
    "card_policy_versions": (
        (
            "ck_card_policy_effective_range",
            "effective_to IS NULL OR effective_to > effective_from",
        ),
    ),
    "payment_transaction_events": (
        (
            "ck_payment_event_type",
            "event_type IN ('APPROVAL', 'CANCELLATION', 'CORRECTION')",
        ),
        ("ck_payment_amount_nonzero", "amount_krw <> 0"),
        (
            "ck_payment_reward_nonnegative",
            "actual_reward_krw IS NULL OR actual_reward_krw >= 0",
        ),
        (
            "ck_payment_reversal_reference",
            "event_type = 'APPROVAL' OR original_approval_id IS NOT NULL",
        ),
    ),
    "benefit_calculation_runs": (
        ("ck_calculation_run_number_positive", "run_number > 0"),
        (
            "ck_calculation_top_missed_nonnegative",
            "top_missed_benefit_krw IS NULL OR top_missed_benefit_krw >= 0",
        ),
    ),
    "benefit_calculation_entries": (
        ("ck_calculation_entry_rank_positive", "rank > 0"),
        ("ck_calculation_expected_nonnegative", "expected_benefit_krw >= 0"),
        (
            "ck_calculation_actual_nonnegative",
            "actual_reward_krw IS NULL OR actual_reward_krw >= 0",
        ),
        (
            "ck_calculation_missed_nonnegative",
            "missed_benefit_krw IS NULL OR missed_benefit_krw >= 0",
        ),
        (
            "ck_calculation_confidence_range",
            "confidence BETWEEN 0 AND 100",
        ),
    ),
    "outbox_messages": (
        (
            "ck_outbox_status",
            """
            status IN (
                'PENDING',
                'PROCESSING',
                'PUBLISHED',
                'TERMINAL_FAILED'
            )
            """,
        ),
        ("ck_outbox_attempt_nonnegative", "attempt_count >= 0"),
    ),
}


def _check_names(inspector: sa.Inspector, table: str) -> set[str]:
    return {
        str(item["name"])
        for item in inspector.get_check_constraints(table)
        if item.get("name")
    }


def _unique_names(inspector: sa.Inspector, table: str) -> set[str]:
    return {
        str(item["name"])
        for item in inspector.get_unique_constraints(table)
        if item.get("name")
    }


def upgrade() -> None:
    """기존 데이터와 신규 저장 모두 같은 업무 불변조건을 적용한다."""

    bind = op.get_bind()
    # 로컬 SQLite의 신규 스키마는 0001에서 현재 ORM 메타데이터로 생성되므로
    # 이미 제약을 포함한다. ALTER CONSTRAINT를 지원하지 않는 SQLite에는 별도
    # 변경을 시도하지 않는다.
    if bind.dialect.name != "postgresql":
        return
    inspector = sa.inspect(bind)
    for table, constraints in CHECK_CONSTRAINTS.items():
        existing = _check_names(inspector, table)
        for name, condition in constraints:
            if name not in existing:
                op.create_check_constraint(name, table, condition)

    unique_name = "uq_calculation_event_run_number"
    if unique_name not in _unique_names(inspector, "benefit_calculation_runs"):
        op.create_unique_constraint(
            unique_name,
            "benefit_calculation_runs",
            ["transaction_event_id", "run_number"],
        )

    # 문자열 카드 코드와 시간 범위를 함께 비교하기 위해 btree_gist를 사용한다.
    # [시작, 종료) 범위가 겹치는 정책 두 개가 동시에 유효해지는 일을 막는다.
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
    op.execute(
        """
        DO $$
        BEGIN
          IF NOT EXISTS (
            SELECT 1
            FROM pg_constraint
            WHERE conname = 'ex_card_policy_effective_range'
          ) THEN
            ALTER TABLE card_policy_versions
            ADD CONSTRAINT ex_card_policy_effective_range
            EXCLUDE USING gist (
              card_code WITH =,
              tstzrange(
                effective_from,
                COALESCE(effective_to, 'infinity'::timestamptz),
                '[)'
              ) WITH &&
            );
          END IF;
        END
        $$;
        """
    )


def downgrade() -> None:
    """추가한 제약만 제거하고 업무 데이터는 보존한다."""

    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return
    op.execute(
        """
        ALTER TABLE card_policy_versions
        DROP CONSTRAINT IF EXISTS ex_card_policy_effective_range
        """
    )
    op.drop_constraint(
        "uq_calculation_event_run_number",
        "benefit_calculation_runs",
        type_="unique",
    )
    for table, constraints in reversed(tuple(CHECK_CONSTRAINTS.items())):
        for name, _ in reversed(constraints):
            op.drop_constraint(name, table, type_="check")
