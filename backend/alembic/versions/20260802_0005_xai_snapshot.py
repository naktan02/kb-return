"""계산 시점의 설명 가능한 추천 근거를 보존한다.

Revision ID: 20260802_0005
Revises: 20260801_0004
"""

import sqlalchemy as sa

from alembic import op

revision = "20260802_0005"
down_revision = "20260801_0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """기존 계산에는 빈 스냅샷을 채우고 이후 계산부터 완전한 근거를 저장한다."""

    op.add_column(
        "benefit_calculation_entries",
        sa.Column(
            "intelligence_snapshot",
            sa.JSON(),
            nullable=False,
            server_default=sa.text("'{}'::json"),
        ),
    )
    op.alter_column(
        "benefit_calculation_entries",
        "intelligence_snapshot",
        server_default=None,
    )


def downgrade() -> None:
    """설명 스냅샷 열만 제거하고 원 계산 결과는 유지한다."""

    op.drop_column("benefit_calculation_entries", "intelligence_snapshot")
