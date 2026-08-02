"""원장, 현재 상태, 정책, 후속 작업을 저장하는 SQLAlchemy 모델.

``*_events``와 계산 실행은 이력을 보존하는 원장이고 ``*_current``는 빠른 조회를
위한 투영이다. 취소·정정이 와도 과거 행을 덮어쓰지 않는 차이를 유지해야 한다.
"""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utcnow() -> datetime:
    """DB 기본값으로 사용할 시간대 정보가 포함된 UTC 현재 시각."""

    return datetime.now(UTC)


class Base(DeclarativeBase):
    pass


# 고객이 '살펴보러 가기'에서 만든 합성 세션. persona에는 실제 개인정보 대신
# 시나리오 코드, 연령대, 관심사, 보유 카드 코드만 저장한다.
class DemoSession(Base):
    __tablename__ = "demo_sessions"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(index=True)
    display_name: Mapped[str] = mapped_column(String(80))
    persona: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class CardProduct(Base):
    """변하지 않는 카드 상품 식별정보와 현재 발급 가능 상태."""

    __tablename__ = "card_products"
    __table_args__ = (
        CheckConstraint(
            "card_type IN ('CREDIT', 'CHECK')",
            name="ck_card_product_type",
        ),
        CheckConstraint(
            "annual_fee_krw >= 0",
            name="ck_card_product_annual_fee_nonnegative",
        ),
    )

    code: Mapped[str] = mapped_column(String(50), primary_key=True)
    name: Mapped[str] = mapped_column(String(150), unique=True)
    card_type: Mapped[str] = mapped_column(String(20))
    annual_fee_krw: Mapped[int] = mapped_column(Integer)
    recommendation_eligible: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    official_application_url: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class CardPolicyVersion(Base):
    """기준일과 시스템 등록일을 함께 보존하는 정책 스냅샷."""

    __tablename__ = "card_policy_versions"
    __table_args__ = (
        UniqueConstraint("card_code", "policy_version", name="uq_card_policy_version"),
        CheckConstraint(
            "effective_to IS NULL OR effective_to > effective_from",
            name="ck_card_policy_effective_range",
        ),
        CheckConstraint(
            "retired_at IS NULL OR retired_at > recorded_at",
            name="ck_card_policy_system_range",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    card_code: Mapped[str] = mapped_column(ForeignKey("card_products.code"), index=True)
    policy_version: Mapped[str] = mapped_column(String(50))
    effective_from: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    effective_to: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    retired_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    policy_document: Mapped[dict] = mapped_column(JSON)
    source_url: Mapped[str] = mapped_column(Text)
    source_sha256: Mapped[str] = mapped_column(String(64))
    source_checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class PaymentTransactionEvent(Base):
    """승인·취소·정정을 받은 순서 그대로 보존하는 append-only 원장."""

    __tablename__ = "payment_transaction_events"
    __table_args__ = (
        UniqueConstraint("source_system", "source_event_id", name="uq_payment_source_event"),
        Index("ix_payment_user_occurred", "user_id", "occurred_at"),
        CheckConstraint(
            "event_type IN ('APPROVAL', 'CANCELLATION', 'CORRECTION')",
            name="ck_payment_event_type",
        ),
        CheckConstraint("amount_krw <> 0", name="ck_payment_amount_nonzero"),
        CheckConstraint(
            "actual_reward_krw IS NULL OR actual_reward_krw >= 0",
            name="ck_payment_reward_nonnegative",
        ),
        CheckConstraint(
            """
            event_type = 'APPROVAL'
            OR original_approval_id IS NOT NULL
            """,
            name="ck_payment_reversal_reference",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    source_system: Mapped[str] = mapped_column(String(50))
    source_event_id: Mapped[str] = mapped_column(String(100))
    idempotency_key: Mapped[str] = mapped_column(String(120), unique=True)
    event_type: Mapped[str] = mapped_column(String(30))
    original_approval_id: Mapped[str | None] = mapped_column(String(100))
    user_id: Mapped[UUID] = mapped_column(index=True)
    approval_id: Mapped[str] = mapped_column(String(100), index=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    posted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    merchant_name: Mapped[str] = mapped_column(String(150))
    merchant_category: Mapped[str] = mapped_column(String(50))
    mcc: Mapped[str | None] = mapped_column(String(4))
    amount_krw: Mapped[int] = mapped_column(BigInteger)
    actual_reward_krw: Mapped[int | None] = mapped_column(BigInteger)
    payment_method: Mapped[str] = mapped_column(String(30))
    issuer_code: Mapped[str] = mapped_column(String(30))
    card_product_code: Mapped[str | None] = mapped_column(String(50))
    processing_state: Mapped[str] = mapped_column(String(30), default="RECEIVED")
    payload_hash: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PaymentTransactionCurrent(Base):
    """원승인별 최신 상태를 빠르게 읽기 위한 변경 가능한 조회 투영."""

    """Mutable projection of the immutable payment-event ledger."""

    __tablename__ = "payment_transactions_current"
    __table_args__ = (
        UniqueConstraint(
            "source_system",
            "approval_id",
            name="uq_payment_current_source_approval",
        ),
        Index("ix_payment_current_user_occurred", "user_id", "occurred_at"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    source_system: Mapped[str] = mapped_column(String(50))
    approval_id: Mapped[str] = mapped_column(String(100))
    user_id: Mapped[UUID] = mapped_column(index=True)
    latest_event_id: Mapped[UUID] = mapped_column(
        ForeignKey("payment_transaction_events.id"), index=True
    )
    processing_state: Mapped[str] = mapped_column(String(30), default="RECEIVED")
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class BenefitCalculationRun(Base):
    """한 거래를 특정 정책 스냅샷으로 계산한 실행 단위."""

    __tablename__ = "benefit_calculation_runs"
    __table_args__ = (
        UniqueConstraint(
            "transaction_event_id",
            "run_number",
            name="uq_calculation_event_run_number",
        ),
        CheckConstraint("run_number > 0", name="ck_calculation_run_number_positive"),
        CheckConstraint(
            "top_missed_benefit_krw IS NULL OR top_missed_benefit_krw >= 0",
            name="ck_calculation_top_missed_nonnegative",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    transaction_event_id: Mapped[UUID] = mapped_column(
        ForeignKey("payment_transaction_events.id"), index=True
    )
    user_id: Mapped[UUID] = mapped_column(index=True)
    run_number: Mapped[int] = mapped_column(Integer, default=1)
    calculation_state: Mapped[str] = mapped_column(String(30), default="CALCULATED")
    policy_snapshot: Mapped[str] = mapped_column(String(50))
    input_hash: Mapped[str] = mapped_column(String(64))
    output_hash: Mapped[str] = mapped_column(String(64))
    comparison_available: Mapped[bool] = mapped_column(Boolean)
    top_card_code: Mapped[str | None] = mapped_column(String(50))
    top_missed_benefit_krw: Mapped[int | None] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class BenefitCalculationEntry(Base):
    """계산 실행 안에서 카드별 순위·금액·규칙 흔적을 보존하는 행."""

    __tablename__ = "benefit_calculation_entries"
    __table_args__ = (
        UniqueConstraint("run_id", "card_code", name="uq_calculation_run_card"),
        CheckConstraint("rank > 0", name="ck_calculation_entry_rank_positive"),
        CheckConstraint(
            "expected_benefit_krw >= 0",
            name="ck_calculation_expected_nonnegative",
        ),
        CheckConstraint(
            "actual_reward_krw IS NULL OR actual_reward_krw >= 0",
            name="ck_calculation_actual_nonnegative",
        ),
        CheckConstraint(
            "missed_benefit_krw IS NULL OR missed_benefit_krw >= 0",
            name="ck_calculation_missed_nonnegative",
        ),
        CheckConstraint(
            "confidence BETWEEN 0 AND 100",
            name="ck_calculation_confidence_range",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    run_id: Mapped[UUID] = mapped_column(ForeignKey("benefit_calculation_runs.id"), index=True)
    card_code: Mapped[str] = mapped_column(ForeignKey("card_products.code"))
    rank: Mapped[int] = mapped_column(Integer)
    expected_benefit_krw: Mapped[int] = mapped_column(BigInteger)
    actual_reward_krw: Mapped[int | None] = mapped_column(BigInteger)
    missed_benefit_krw: Mapped[int | None] = mapped_column(BigInteger)
    annual_net_benefit_krw: Mapped[int] = mapped_column(BigInteger)
    confidence: Mapped[int] = mapped_column(Integer)
    traces: Mapped[list] = mapped_column(JSON)
    reason_codes: Mapped[list] = mapped_column(JSON)
    # 추천 설명을 조회 때 다시 계산하지 않고 계산 시점 그대로 보존한다. 알고리즘이
    # 바뀐 뒤에도 당시 점수, 가중치, 기여도와 근거 문장을 동일하게 재현할 수 있다.
    intelligence_snapshot: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class InboxMessage(Base):
    """같은 외부 이벤트의 중복 업무 처리를 차단하는 수신 기록."""

    __tablename__ = "inbox_messages"

    idempotency_key: Mapped[str] = mapped_column(String(120), primary_key=True)
    source_system: Mapped[str] = mapped_column(String(50))
    payload_hash: Mapped[str] = mapped_column(String(64))
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class OutboxMessage(Base):
    """DB commit 이후 워커가 수행할 후속 작업을 유실 없이 보관한다."""

    __tablename__ = "outbox_messages"
    __table_args__ = (
        CheckConstraint(
            """
            status IN (
                'PENDING',
                'PROCESSING',
                'PUBLISHED',
                'TERMINAL_FAILED'
            )
            """,
            name="ck_outbox_status",
        ),
        CheckConstraint("attempt_count >= 0", name="ck_outbox_attempt_nonnegative"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    aggregate_type: Mapped[str] = mapped_column(String(50))
    aggregate_id: Mapped[str] = mapped_column(String(100), index=True)
    event_type: Mapped[str] = mapped_column(String(80))
    payload: Mapped[dict] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(30), default="PENDING", index=True)
    attempt_count: Mapped[int] = mapped_column(Integer, default=0)
    available_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class RecommendationEvent(Base):
    """추천 노출·열람·숨김·발급 이동을 상품 개선 지표로 남긴다."""

    __tablename__ = "recommendation_events"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(index=True)
    replay_id: Mapped[UUID | None] = mapped_column(index=True)
    card_code: Mapped[str | None] = mapped_column(String(50))
    event_type: Mapped[str] = mapped_column(String(30))
    event_metadata: Mapped[dict] = mapped_column(JSON, default=dict)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ReconciliationRun(Base):
    """운영 점검 시점의 수신·계산·안내 건수 합계를 보존한다."""

    __tablename__ = "reconciliation_runs"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    business_date: Mapped[str] = mapped_column(String(10), index=True)
    received_count: Mapped[int] = mapped_column(Integer)
    calculated_count: Mapped[int] = mapped_column(Integer)
    notified_count: Mapped[int] = mapped_column(Integer)
    difference_count: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(30))
    details: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AuditEvent(Base):
    """주체·행위·대상·배포 버전과 전후 해시를 남기는 감사 기록."""

    __tablename__ = "audit_events"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    actor_type: Mapped[str] = mapped_column(String(30))
    actor_id: Mapped[str] = mapped_column(String(100))
    action: Mapped[str] = mapped_column(String(80))
    target_type: Mapped[str] = mapped_column(String(50))
    target_id: Mapped[str] = mapped_column(String(100))
    request_id: Mapped[str] = mapped_column(String(100), index=True)
    previous_hash: Mapped[str] = mapped_column(String(64))
    event_hash: Mapped[str] = mapped_column(String(64))
    deployment_version: Mapped[str] = mapped_column(String(80))
    details: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PublicMerchantSyncRun(Base):
    """한국조폐공사 API를 기준일·법정동 단위로 읽은 작업 결과."""

    __tablename__ = "public_merchant_sync_runs"
    __table_args__ = (Index("ix_public_sync_scope", "provider_code", "criterion_date", "emd_code"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    source_name: Mapped[str] = mapped_column(String(80), default="KOMSCO_CARD_FRANCHISES_V3")
    provider_code: Mapped[str] = mapped_column(String(30))
    criterion_date: Mapped[str] = mapped_column(String(8))
    emd_code: Mapped[str] = mapped_column(String(10))
    state: Mapped[str] = mapped_column(String(30), default="RUNNING")
    requested_pages: Mapped[int] = mapped_column(Integer, default=0)
    received_rows: Mapped[int] = mapped_column(Integer, default=0)
    inserted_rows: Mapped[int] = mapped_column(Integer, default=0)
    updated_rows: Mapped[int] = mapped_column(Integer, default=0)
    rejected_rows: Mapped[int] = mapped_column(Integer, default=0)
    response_total_count: Mapped[int | None] = mapped_column(Integer)
    response_hash: Mapped[str | None] = mapped_column(String(64))
    error_code: Mapped[str | None] = mapped_column(String(60))
    error_message: Mapped[str | None] = mapped_column(String(500))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class PublicMerchantRecord(Base):
    """외부 필드와 원문 해시를 보존하는 공공 가맹점 수신 원장."""

    __tablename__ = "public_merchant_records"
    __table_args__ = (
        UniqueConstraint("source_name", "source_record_key", name="uq_public_merchant_source_key"),
        Index("ix_public_merchant_scope", "provider_code", "criterion_date", "emd_code"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    sync_run_id: Mapped[UUID] = mapped_column(
        ForeignKey("public_merchant_sync_runs.id"), index=True
    )
    source_name: Mapped[str] = mapped_column(String(80))
    source_record_key: Mapped[str] = mapped_column(String(64))
    provider_code: Mapped[str] = mapped_column(String(30))
    criterion_date: Mapped[str] = mapped_column(String(8))
    emd_code: Mapped[str] = mapped_column(String(10))
    merchant_name: Mapped[str] = mapped_column(String(200), index=True)
    road_address: Mapped[str | None] = mapped_column(String(300))
    lot_address: Mapped[str | None] = mapped_column(String(300))
    merchant_category: Mapped[str | None] = mapped_column(String(100))
    phone_number_masked: Mapped[str | None] = mapped_column(String(50))
    latitude: Mapped[float | None] = mapped_column(Numeric(10, 7))
    longitude: Mapped[float | None] = mapped_column(Numeric(10, 7))
    raw_payload: Mapped[dict] = mapped_column(JSON)
    raw_payload_hash: Mapped[str] = mapped_column(String(64))
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class MerchantPlace(Base):
    """지도 검색에 필요한 이름·업종·검증 좌표를 모은 조회용 가맹점."""

    __tablename__ = "merchant_places"
    __table_args__ = (
        UniqueConstraint("canonical_key", name="uq_merchant_place_canonical_key"),
        Index("ix_merchant_place_emd_category", "emd_code", "merchant_category"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    canonical_key: Mapped[str] = mapped_column(String(64))
    display_name: Mapped[str] = mapped_column(String(200), index=True)
    normalized_address: Mapped[str] = mapped_column(String(300))
    emd_code: Mapped[str] = mapped_column(String(10), index=True)
    merchant_category: Mapped[str | None] = mapped_column(String(100), index=True)
    latitude: Mapped[float | None] = mapped_column(Numeric(10, 7))
    longitude: Mapped[float | None] = mapped_column(Numeric(10, 7))
    source_priority: Mapped[int] = mapped_column(Integer, default=50)
    provenance: Mapped[list] = mapped_column(JSON, default=list)
    active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )
