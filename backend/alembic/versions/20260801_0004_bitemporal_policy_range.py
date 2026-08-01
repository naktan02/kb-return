"""정책 유효기간과 시스템 등록기간을 함께 보호한다.

Revision ID: 20260801_0004
Revises: 20260731_0003
"""

from alembic import op

revision = "20260801_0004"
down_revision = "20260731_0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """같은 유효기간의 정책 정정본을 이력 손실 없이 등록할 수 있게 한다."""

    op.create_check_constraint(
        "ck_card_policy_system_range",
        "card_policy_versions",
        "retired_at IS NULL OR retired_at > recorded_at",
    )
    op.execute(
        """
        ALTER TABLE card_policy_versions
        DROP CONSTRAINT IF EXISTS ex_card_policy_effective_range
        """
    )
    op.execute(
        """
        ALTER TABLE card_policy_versions
        ADD CONSTRAINT ex_card_policy_bitemporal_range
        EXCLUDE USING gist (
          card_code WITH =,
          tstzrange(
            effective_from,
            COALESCE(effective_to, 'infinity'::timestamptz),
            '[)'
          ) WITH &&,
          tstzrange(
            recorded_at,
            COALESCE(retired_at, 'infinity'::timestamptz),
            '[)'
          ) WITH &&
        )
        """
    )


def downgrade() -> None:
    """현재 시스템 버전끼리 유효기간이 겹치지 않는 제약으로 되돌린다."""

    op.execute(
        """
        ALTER TABLE card_policy_versions
        DROP CONSTRAINT IF EXISTS ex_card_policy_bitemporal_range
        """
    )
    op.execute(
        """
        ALTER TABLE card_policy_versions
        ADD CONSTRAINT ex_card_policy_effective_range
        EXCLUDE USING gist (
          card_code WITH =,
          tstzrange(
            effective_from,
            COALESCE(effective_to, 'infinity'::timestamptz),
            '[)'
          ) WITH &&
        )
        WHERE (retired_at IS NULL)
        """
    )
    op.drop_constraint(
        "ck_card_policy_system_range",
        "card_policy_versions",
        type_="check",
    )
