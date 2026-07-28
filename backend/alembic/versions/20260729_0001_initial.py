"""Initial KB Re:Turn append-only ledger schema."""

from alembic import op

from app.infrastructure.models import Base

revision = "20260729_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)

    if bind.dialect.name == "postgresql":
        op.execute(
            """
            CREATE OR REPLACE FUNCTION kbreturn_reject_mutation()
            RETURNS trigger AS $$
            BEGIN
              RAISE EXCEPTION 'append-only relation % cannot be mutated', TG_TABLE_NAME;
            END;
            $$ LANGUAGE plpgsql;
            """
        )
        for table in (
            "payment_transaction_events",
            "benefit_calculation_entries",
            "audit_events",
        ):
            op.execute(
                f"""
                CREATE TRIGGER {table}_append_only
                BEFORE UPDATE OR DELETE ON {table}
                FOR EACH ROW EXECUTE FUNCTION kbreturn_reject_mutation();
                """
            )
        tenant_tables = (
            "demo_sessions",
            "payment_transaction_events",
            "payment_transactions_current",
            "benefit_calculation_runs",
            "recommendation_events",
        )
        for table in tenant_tables:
            op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;")
            op.execute(
                f"""
                CREATE POLICY {table}_tenant_isolation ON {table}
                USING (
                  user_id = NULLIF(
                    current_setting('app.current_user_id', true),
                    ''
                  )::uuid
                )
                WITH CHECK (
                  user_id = NULLIF(
                    current_setting('app.current_user_id', true),
                    ''
                  )::uuid
                );
                """
            )
        op.execute("GRANT USAGE ON SCHEMA public TO kbreturn_app;")
        op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO kbreturn_app;")
        op.execute("GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO kbreturn_app;")
        op.execute("CREATE EXTENSION IF NOT EXISTS postgis;")


def downgrade() -> None:
    bind = op.get_bind()
    Base.metadata.drop_all(bind=bind)
