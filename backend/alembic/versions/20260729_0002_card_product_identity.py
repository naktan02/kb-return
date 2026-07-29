"""Separate card issuer and product identities in the payment event ledger."""

import sqlalchemy as sa
from alembic import op

revision = "20260729_0002"
down_revision = "20260729_0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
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
    op.drop_index(
        "ix_payment_event_card_product",
        table_name="payment_transaction_events",
    )
    op.drop_column("payment_transaction_events", "card_product_code")
