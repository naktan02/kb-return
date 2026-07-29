from __future__ import annotations

import hashlib
import json
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.catalog import PolicyCatalog
from app.domain.engine import BenefitEngine
from app.domain.types import (
    CandidateResult,
    EventType,
    PaymentEventIn,
    RuleTrace,
    TransactionContext,
)
from app.infrastructure.models import (
    AuditEvent,
    BenefitCalculationEntry,
    BenefitCalculationRun,
    InboxMessage,
    OutboxMessage,
    PaymentTransactionCurrent,
    PaymentTransactionEvent,
)


def payload_digest(payload: dict) -> str:
    return hashlib.sha256(
        json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str).encode()
    ).hexdigest()


async def ingest_and_calculate(
    session: AsyncSession,
    event: PaymentEventIn,
    idempotency_key: str,
    catalog: PolicyCatalog,
    request_id: str,
    previous_month_spend_krw: int = 450_000,
) -> tuple[PaymentTransactionEvent, BenefitCalculationRun, list[CandidateResult], bool]:
    if session.bind is not None and session.bind.dialect.name == "postgresql":
        await session.execute(
            text("SELECT set_config('app.current_user_id', :user_id, true)"),
            {"user_id": str(event.user_id)},
        )
    existing = await session.scalar(
        select(PaymentTransactionEvent).where(
            PaymentTransactionEvent.idempotency_key == idempotency_key
        )
    )
    if existing:
        run = await session.scalar(
            select(BenefitCalculationRun)
            .where(BenefitCalculationRun.transaction_event_id == existing.id)
            .order_by(BenefitCalculationRun.run_number.desc())
        )
        entries = (
            await session.scalars(
                select(BenefitCalculationEntry)
                .where(BenefitCalculationEntry.run_id == run.id)
                .order_by(BenefitCalculationEntry.rank)
            )
        ).all()
        candidates = [
            CandidateResult(
                card_code=row.card_code,
                card_name=catalog.by_code[row.card_code].name,
                card_type=catalog.by_code[row.card_code].card_type,
                expected_benefit_krw=row.expected_benefit_krw,
                actual_reward_krw=row.actual_reward_krw,
                missed_benefit_krw=row.missed_benefit_krw,
                annual_net_benefit_krw=row.annual_net_benefit_krw,
                annual_fee_krw=catalog.by_code[row.card_code].annual_fee_krw,
                confidence=row.confidence,
                policy_version=catalog.by_code[row.card_code].policy_version,
                source_url=catalog.by_code[row.card_code].source_url,
                traces=row.traces,
                reason_codes=row.reason_codes,
                accent=catalog.by_code[row.card_code].accent,
                tags=catalog.by_code[row.card_code].tags,
            )
            for row in entries
        ]
        return existing, run, candidates, True

    payload = event.model_dump(mode="json")
    digest = payload_digest(payload)
    transaction = PaymentTransactionEvent(
        source_system=event.source_system,
        source_event_id=event.source_event_id,
        idempotency_key=idempotency_key,
        event_type=event.event_type.value,
        original_approval_id=event.original_approval_id,
        user_id=event.user_id,
        approval_id=event.approval_id,
        occurred_at=event.occurred_at,
        posted_at=event.posted_at,
        merchant_name=event.merchant_name,
        merchant_category=event.merchant_category,
        mcc=event.mcc,
        amount_krw=event.amount_krw,
        actual_reward_krw=event.actual_reward_krw,
        payment_method=event.payment_method,
        issuer_code=event.issuer_code,
        card_product_code=event.card_product_code,
        processing_state="RECEIVED",
        payload_hash=digest,
    )
    session.add(
        InboxMessage(
            idempotency_key=idempotency_key, source_system=event.source_system, payload_hash=digest
        )
    )
    session.add(transaction)
    await session.flush()

    projection_approval_id = (
        event.original_approval_id
        if event.event_type != EventType.APPROVAL and event.original_approval_id
        else event.approval_id
    )
    current = await session.scalar(
        select(PaymentTransactionCurrent).where(
            PaymentTransactionCurrent.source_system == event.source_system,
            PaymentTransactionCurrent.approval_id == projection_approval_id,
        )
    )
    if current is None:
        current = PaymentTransactionCurrent(
            source_system=event.source_system,
            approval_id=projection_approval_id,
            user_id=event.user_id,
            latest_event_id=transaction.id,
            processing_state="NORMALIZED",
            occurred_at=event.occurred_at,
        )
        session.add(current)
    else:
        current.latest_event_id = transaction.id
        current.processing_state = (
            "CANCELLED" if event.event_type == EventType.CANCELLATION else "CORRECTED"
        )
    await session.flush()

    tx_context = TransactionContext(
        transaction_id=transaction.id,
        merchant_name=event.merchant_name,
        merchant_category=event.merchant_category,
        amount_krw=abs(event.amount_krw),
        actual_reward_krw=event.actual_reward_krw,
        payment_method=event.payment_method,
        previous_month_spend_krw=previous_month_spend_krw,
    )
    engine = BenefitEngine(catalog)
    candidates = engine.rank(tx_context)
    if event.event_type != EventType.APPROVAL:
        candidates = [
            candidate.model_copy(
                update={
                    "expected_benefit_krw": 0,
                    "missed_benefit_krw": 0 if event.actual_reward_krw is not None else None,
                    "annual_net_benefit_krw": 0,
                    "reason_codes": ["REVERSAL_EVENT", "NO_RECOMMENDATION"],
                    "traces": [
                        RuleTrace(
                            rule_id="reversal",
                            label="취소·정정 반대 이벤트",
                            outcome="REVERSED",
                            reason="원승인 혜택 계산을 상쇄하므로 신규 추천을 생성하지 않습니다.",
                        )
                    ],
                }
            )
            for candidate in candidates
        ]
    input_hash, output_hash = engine.calculation_hash(tx_context, candidates)
    top = candidates[0] if candidates else None

    run = BenefitCalculationRun(
        transaction_event_id=transaction.id,
        user_id=event.user_id,
        run_number=1,
        calculation_state="CALCULATED",
        policy_snapshot=catalog.snapshot_id,
        input_hash=input_hash,
        output_hash=output_hash,
        comparison_available=event.actual_reward_krw is not None,
        top_card_code=top.card_code if top else None,
        top_missed_benefit_krw=top.missed_benefit_krw if top else None,
    )
    session.add(run)
    await session.flush()

    for rank, candidate in enumerate(candidates, start=1):
        session.add(
            BenefitCalculationEntry(
                run_id=run.id,
                card_code=candidate.card_code,
                rank=rank,
                expected_benefit_krw=candidate.expected_benefit_krw,
                actual_reward_krw=candidate.actual_reward_krw,
                missed_benefit_krw=candidate.missed_benefit_krw,
                annual_net_benefit_krw=candidate.annual_net_benefit_krw,
                confidence=candidate.confidence,
                traces=[trace.model_dump(mode="json") for trace in candidate.traces],
                reason_codes=candidate.reason_codes,
            )
        )

    if event.event_type == EventType.APPROVAL:
        current.processing_state = "CALCULATED"
    outbox = OutboxMessage(
        aggregate_type="benefit_replay",
        aggregate_id=str(run.id),
        event_type="BENEFIT_REPLAY_CALCULATED",
        payload={
            "user_id": str(event.user_id),
            "run_id": str(run.id),
            "transaction_id": str(transaction.id),
            "transaction_current_id": str(current.id),
            "top_card_code": top.card_code if top else None,
            "missed_benefit_krw": top.missed_benefit_krw if top else None,
        },
    )
    session.add(outbox)

    previous_hash = "0" * 64
    audit_payload = {
        "transaction_id": str(transaction.id),
        "run_id": str(run.id),
        "input_hash": input_hash,
        "output_hash": output_hash,
    }
    event_hash = payload_digest({"previous_hash": previous_hash, **audit_payload})
    session.add(
        AuditEvent(
            actor_type="SYSTEM",
            actor_id=event.source_system,
            action="BENEFIT_REPLAY_CALCULATED",
            target_type="BENEFIT_CALCULATION_RUN",
            target_id=str(run.id),
            request_id=request_id,
            previous_hash=previous_hash,
            event_hash=event_hash,
            deployment_version="runtime",
            details=audit_payload,
        )
    )
    await session.commit()
    return transaction, run, candidates, False


async def get_replay_rows(
    session: AsyncSession, user_id: UUID
) -> list[tuple[BenefitCalculationRun, PaymentTransactionEvent]]:
    rows = (
        await session.execute(
            select(BenefitCalculationRun, PaymentTransactionEvent)
            .join(
                PaymentTransactionEvent,
                PaymentTransactionEvent.id == BenefitCalculationRun.transaction_event_id,
            )
            .where(BenefitCalculationRun.user_id == user_id)
            .order_by(PaymentTransactionEvent.occurred_at.desc())
        )
    ).all()
    return list(rows)


async def get_replay_detail(
    session: AsyncSession, user_id: UUID, run_id: UUID, catalog: PolicyCatalog
) -> tuple[BenefitCalculationRun, PaymentTransactionEvent, list[CandidateResult]] | None:
    row = (
        await session.execute(
            select(BenefitCalculationRun, PaymentTransactionEvent)
            .join(
                PaymentTransactionEvent,
                PaymentTransactionEvent.id == BenefitCalculationRun.transaction_event_id,
            )
            .where(
                BenefitCalculationRun.id == run_id,
                BenefitCalculationRun.user_id == user_id,
            )
        )
    ).first()
    if not row:
        return None
    run, transaction = row
    entries = (
        await session.scalars(
            select(BenefitCalculationEntry)
            .where(BenefitCalculationEntry.run_id == run_id)
            .order_by(BenefitCalculationEntry.rank)
        )
    ).all()
    candidates = [
        CandidateResult(
            card_code=entry.card_code,
            card_name=catalog.by_code[entry.card_code].name,
            card_type=catalog.by_code[entry.card_code].card_type,
            expected_benefit_krw=entry.expected_benefit_krw,
            actual_reward_krw=entry.actual_reward_krw,
            missed_benefit_krw=entry.missed_benefit_krw,
            annual_net_benefit_krw=entry.annual_net_benefit_krw,
            annual_fee_krw=catalog.by_code[entry.card_code].annual_fee_krw,
            confidence=entry.confidence,
            policy_version=catalog.by_code[entry.card_code].policy_version,
            source_url=catalog.by_code[entry.card_code].source_url,
            traces=entry.traces,
            reason_codes=entry.reason_codes,
            accent=catalog.by_code[entry.card_code].accent,
            tags=catalog.by_code[entry.card_code].tags,
        )
        for entry in entries
    ]
    return run, transaction, candidates
