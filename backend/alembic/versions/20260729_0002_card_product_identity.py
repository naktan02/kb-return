"""결제 원장에서 카드사와 카드 상품 식별자를 분리한다."""

import sqlalchemy as sa
from alembic import op

revision = "20260729_0002"
down_revision = "20260729_0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """기존 설치에도 안전하게 상품 코드 열과 조회 인덱스를 추가한다."""

    # 배포 재시도나 일부 적용 상태에서도 실패하지 않도록 실제 열·인덱스를 확인한다.
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {
        column["name"] for column in inspector.get_columns("payment_transaction_events")
    }
    if "card_product_code" not in columns:
        op.add_column(
            "payment_transaction_events",
            sa.Column("card_product_code", sa.String(length=50), nullable=True),
        )
    indexes = {
        index["name"] for index in inspector.get_indexes("payment_transaction_events")
    }
    if "ix_payment_event_card_product" not in indexes:
        op.create_index(
            "ix_payment_event_card_product",
            "payment_transaction_events",
            ["card_product_code"],
            unique=False,
        )


def downgrade() -> None:
    """상품 코드 인덱스와 열을 제거해 이전 계약으로 되돌린다."""

    op.drop_index(
        "ix_payment_event_card_product",
        table_name="payment_transaction_events",
    )
    op.drop_column("payment_transaction_events", "card_product_code")
