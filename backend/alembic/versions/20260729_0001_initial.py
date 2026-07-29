"""KB Re:Turn 최초 원장·정책·후속작업 스키마를 만든다."""

from alembic import op

from app.infrastructure.models import Base

revision = "20260729_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    """전체 테이블을 만들고 PostgreSQL 전용 원장 보호·RLS·PostGIS를 설정한다."""

    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)

    if bind.dialect.name == "postgresql":
        # 원장 테이블의 UPDATE/DELETE를 애플리케이션 실수와 무관하게 DB에서
        # 거절한다. 정정은 기존 행 수정이 아니라 새 이벤트와 새 계산 실행으로 남긴다.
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
        # 사용자별 행은 세션의 app.current_user_id와 일치할 때만 읽고 쓸 수 있다.
        # API 서비스가 WHERE 조건을 빠뜨려도 DB가 마지막 격리 경계가 된다.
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
    """개발 환경의 전체 초기 스키마를 제거한다. 운영 롤백에는 사용하지 않는다."""

    bind = op.get_bind()
    Base.metadata.drop_all(bind=bind)
