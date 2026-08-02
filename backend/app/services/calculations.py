"""결제 이벤트 한 건을 원장·혜택 계산·후속 작업까지 일관되게 처리한다.

수신 원장, 현재 상태 투영, 계산 결과, Outbox, 감사기록은 마지막 한 번의 commit으로
저장한다. 이 경계를 나누면 결제는 남았지만 후속 안내가 사라질 수 있으므로 외부
메시지 발행은 이 함수 안에서 직접 수행하지 않는다.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.catalog import PolicyCatalog
from app.domain.engine import BenefitEngine
from app.domain.types import (
    CandidateResult,
    EventType,
    PaymentEventIn,
    RecommendationIntelligence,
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

KOREA_TIMEZONE = ZoneInfo("Asia/Seoul")


def _restore_intelligence_snapshot(
    payload: dict | None,
) -> RecommendationIntelligence | None:
    """저장된 XAI 근거가 있는 계산만 당시 스냅샷으로 복원한다.

    마이그레이션 이전의 계산은 빈 객체이므로 기존 결정론적 계산으로 안전하게
    대체한다. 새 계산은 이 경로에서 재산출하지 않아 알고리즘 변경의 영향을 받지 않는다.
    """

    return RecommendationIntelligence.model_validate(payload) if payload else None


def month_window(occurred_at: datetime) -> tuple[datetime, datetime]:
    """결제 시각이 속한 한국 시간 기준 월의 시작과 다음 달 시작을 반환한다."""

    local_time = occurred_at.astimezone(KOREA_TIMEZONE)
    month_start = local_time.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    if month_start.month == 12:
        next_month = month_start.replace(year=month_start.year + 1, month=1)
    else:
        next_month = month_start.replace(month=month_start.month + 1)
    return month_start.astimezone(UTC), next_month.astimezone(UTC)


def previous_month_window(occurred_at: datetime) -> tuple[datetime, datetime]:
    """결제 시각 직전 달의 한국 시간 기준 시작과 끝을 반환한다."""

    current_start, _ = month_window(occurred_at)
    local_start = current_start.astimezone(KOREA_TIMEZONE)
    if local_start.month == 1:
        previous_start = local_start.replace(year=local_start.year - 1, month=12)
    else:
        previous_start = local_start.replace(month=local_start.month - 1)
    return previous_start.astimezone(UTC), current_start


async def previous_month_spend_by_card_from_ledger(
    session: AsyncSession,
    *,
    user_id: UUID,
    occurred_at: datetime,
    catalog: PolicyCatalog,
) -> dict[str, int]:
    """실제 이전 달 결제에서 카드별 실적 제외 업종을 뺀 이용금액을 계산한다."""

    previous_start, current_start = previous_month_window(occurred_at)
    rows = await session.execute(
        select(
            PaymentTransactionEvent.card_product_code,
            PaymentTransactionEvent.merchant_category,
            PaymentTransactionEvent.amount_krw,
        ).where(
            PaymentTransactionEvent.user_id == user_id,
            PaymentTransactionEvent.event_type == EventType.APPROVAL.value,
            PaymentTransactionEvent.card_product_code.in_(list(catalog.by_code)),
            PaymentTransactionEvent.occurred_at >= previous_start,
            PaymentTransactionEvent.occurred_at < current_start,
        )
    )
    spend: dict[str, int] = {}
    for card_code, category, amount_krw in rows.all():
        code = str(card_code)
        if str(category) in catalog.by_code[code].performance_exclusions:
            continue
        spend[code] = spend.get(code, 0) + abs(int(amount_krw))
    return spend


async def current_month_spend_by_card_from_ledger(
    session: AsyncSession,
    *,
    user_id: UUID,
    occurred_at: datetime,
    catalog: PolicyCatalog,
) -> dict[str, int]:
    """이번 달 승인 중 카드별 실적 산입 금액만 합산한다.

    다음 달 혜택 구간은 전월 금액이 아니라 이번 달 현재까지의 이용금액으로
    준비해야 한다. 정책의 실적 제외 업종을 같은 기준으로 제거하고 원 단위
    정수만 반환한다.
    """

    current_start, next_start = month_window(occurred_at)
    rows = await session.execute(
        select(
            PaymentTransactionEvent.card_product_code,
            PaymentTransactionEvent.merchant_category,
            PaymentTransactionEvent.amount_krw,
        ).where(
            PaymentTransactionEvent.user_id == user_id,
            PaymentTransactionEvent.event_type == EventType.APPROVAL.value,
            PaymentTransactionEvent.card_product_code.in_(list(catalog.by_code)),
            PaymentTransactionEvent.occurred_at >= current_start,
            PaymentTransactionEvent.occurred_at < next_start,
        )
    )
    spend: dict[str, int] = {}
    for card_code, category, amount_krw in rows.all():
        code = str(card_code)
        if str(category) in catalog.by_code[code].performance_exclusions:
            continue
        spend[code] = spend.get(code, 0) + abs(int(amount_krw))
    return spend


async def monthly_cap_usage_by_card(
    session: AsyncSession,
    *,
    user_id: UUID,
    occurred_at: datetime,
) -> dict[str, dict[str, int]]:
    """실제로 사용한 카드의 같은 달 혜택 규칙별 적용 금액을 합산한다."""

    month_start, next_month = month_window(occurred_at)
    rows = await session.execute(
        select(BenefitCalculationEntry.card_code, BenefitCalculationEntry.traces)
        .join(BenefitCalculationRun, BenefitCalculationEntry.run_id == BenefitCalculationRun.id)
        .join(
            PaymentTransactionEvent,
            BenefitCalculationRun.transaction_event_id == PaymentTransactionEvent.id,
        )
        .where(
            PaymentTransactionEvent.user_id == user_id,
            PaymentTransactionEvent.event_type == EventType.APPROVAL.value,
            PaymentTransactionEvent.card_product_code == BenefitCalculationEntry.card_code,
            PaymentTransactionEvent.occurred_at >= month_start,
            PaymentTransactionEvent.occurred_at < occurred_at,
            PaymentTransactionEvent.occurred_at < next_month,
        )
    )
    usage: dict[str, dict[str, int]] = {}
    for card_code, traces in rows.all():
        card_usage = usage.setdefault(str(card_code), {})
        for trace in traces:
            if trace.get("outcome") != "APPLIED":
                continue
            rule_id = str(trace.get("rule_id") or "")
            if not rule_id:
                continue
            card_usage[rule_id] = card_usage.get(rule_id, 0) + int(
                trace.get("applied_benefit_krw") or 0
            )
    return usage


def payload_digest(payload: dict) -> str:
    """키 순서와 날짜 표현을 정규화한 뒤 감사 가능한 SHA-256을 반환한다."""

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
    previous_month_spend_by_card: dict[str, int] | None = None,
    known_monthly_cap_usage: dict[str, dict[str, int]] | None = None,
    known_ledger_previous_spend: dict[str, int] | None = None,
    *,
    commit: bool = True,
    tenant_context_is_set: bool = False,
    trusted_new_event: bool = False,
    persisted_candidate_limit: int | None = None,
) -> tuple[PaymentTransactionEvent, BenefitCalculationRun, list[CandidateResult], bool]:
    """결제 이벤트를 한 번만 업무 처리하고 계산 결과까지 원자적으로 저장한다.

    마지막 bool은 이미 처리한 중복 요청인지 나타낸다. 중복인 경우 새 계산이나
    메시지를 만들지 않고 최초 결과를 그대로 복원해 반환한다.
    """

    # PostgreSQL에서는 요청 사용자를 세션 변수로 전달해 RLS 조건을 활성화한다.
    # SQLite 단위 테스트에는 해당 함수가 없으므로 dialect를 확인한 뒤 실행한다.
    if (
        not tenant_context_is_set
        and session.bind is not None
        and session.bind.dialect.name == "postgresql"
    ):
        await session.execute(
            text("SELECT set_config('app.current_user_id', :user_id, true)"),
            {"user_id": str(event.user_id)},
        )
    existing = None
    if not trusted_new_event:
        existing = await session.scalar(
            select(PaymentTransactionEvent).where(
                PaymentTransactionEvent.idempotency_key == idempotency_key
            )
        )
    if existing:
        # 네트워크 재시도로 같은 요청이 들어와도 저장 행을 늘리지 않는다. 계산원장
        # 최신 버전과 후보를 읽어 최초 요청과 같은 응답을 재구성한다.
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
                intelligence_snapshot=_restore_intelligence_snapshot(row.intelligence_snapshot),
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

    # payload_hash는 민감한 원문을 로그로 남기지 않고 같은 입력인지 확인하기 위한
    # 값이다. Inbox와 수신 원장을 flush해 이후 행들이 안정적인 ID를 참조하게 한다.
    payload = event.model_dump(mode="json")
    digest = payload_digest(payload)
    transaction = PaymentTransactionEvent(
        **({"id": uuid4()} if trusted_new_event else {}),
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
    if trusted_new_event:
        # 계산원장 행을 마지막에 일괄 저장하더라도 참조 대상인 거래는 먼저
        # PostgreSQL에 둔다. 일반 경로보다 조회는 생략하면서 외래키 순서는 지킨다.
        await session.flush([transaction])
    else:
        await session.flush()

    # 취소·정정은 새 승인처럼 보이면 안 된다. 원승인 키로 현재 상태 투영을 찾아
    # 최신 이벤트만 가리키게 하되, 앞서 저장한 이벤트 원장 행은 수정하지 않는다.
    projection_approval_id = (
        event.original_approval_id
        if event.event_type != EventType.APPROVAL and event.original_approval_id
        else event.approval_id
    )
    current = None
    if not trusted_new_event:
        current = await session.scalar(
            select(PaymentTransactionCurrent).where(
                PaymentTransactionCurrent.source_system == event.source_system,
                PaymentTransactionCurrent.approval_id == projection_approval_id,
            )
        )
    if current is None:
        current = PaymentTransactionCurrent(
            **({"id": uuid4()} if trusted_new_event else {}),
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
    if not trusted_new_event:
        await session.flush()

    # 엔진에는 원장 모델을 직접 넘기지 않고 정책 계산에 필요한 값만 담은 불변
    # 컨텍스트를 전달한다. 취소금액은 음수일 수 있어 비교 계산 기준은 절댓값이다.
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
    # 여러 합성 거래를 한 트랜잭션으로 준비할 때는 호출자가 앞선 거래의 한도와
    # 직전 달 실적을 메모리에서 넘긴다. 일반 결제 API는 기존처럼 원장을 조회한다.
    # 두 경로 모두 같은 엔진과 같은 계산원장 모델을 사용하므로 계산 결과는 같다.
    cap_usage = (
        known_monthly_cap_usage
        if known_monthly_cap_usage is not None
        else await monthly_cap_usage_by_card(
            session,
            user_id=event.user_id,
            occurred_at=event.occurred_at,
        )
    )
    ledger_previous_spend = (
        known_ledger_previous_spend
        if known_ledger_previous_spend is not None
        else await previous_month_spend_by_card_from_ledger(
            session,
            user_id=event.user_id,
            occurred_at=event.occurred_at,
            catalog=catalog,
        )
    )
    candidates = engine.rank(
        tx_context,
        cap_used_by_card_rule=cap_usage,
        previous_month_spend_by_card={
            **(previous_month_spend_by_card or {}),
            **ledger_previous_spend,
        },
    )
    if event.event_type != EventType.APPROVAL:
        # 취소·정정은 원거래의 효과를 되돌리는 사건이므로 신규 추천을 만들지 않는다.
        # 후보 형태는 응답 계약을 유지하되 금액을 0으로 만들고 사유를 명시한다.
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
        **({"id": uuid4()} if trusted_new_event else {}),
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
    if trusted_new_event:
        # 현재 상태와 계산 실행을 먼저 확정한 뒤 카드별 계산원장은 최종 commit에서
        # 묶어 저장한다. 거래마다 네 번 flush하던 기존 준비 비용을 절반으로 줄인다.
        await session.flush([current, run])
    else:
        await session.flush()

    # 계산 결과를 JSON 한 덩어리로 저장하지 않고 카드별 불변 행으로 남겨 순위와
    # 근거를 조회할 수 있게 한다. 합성 세션은 전체 후보로 해시와 순위를 확정한 뒤
    # 화면에 쓰는 상위 후보만 저장하고, 일반 결제는 전체 후보를 그대로 보존한다.
    # 재계산 시에는 기존 행 수정 대신 새 run을 만든다.
    persisted_candidates = (
        candidates[:persisted_candidate_limit]
        if persisted_candidate_limit is not None
        else candidates
    )
    for rank, candidate in enumerate(persisted_candidates, start=1):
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
                intelligence_snapshot=candidate.intelligence.model_dump(mode="json"),
            )
        )

    if event.event_type == EventType.APPROVAL:
        current.processing_state = "CALCULATED"
    # 외부 알림을 여기서 바로 보내지 않는다. 업무 데이터와 같은 트랜잭션에
    # Outbox를 기록하면 commit 직후 프로세스가 종료돼도 워커가 다시 처리할 수 있다.
    outbox = OutboxMessage(
        **({"id": uuid4()} if trusted_new_event else {}),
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

    # 감사 이벤트는 입력·출력 원문 대신 검증 가능한 해시와 식별자만 저장한다.
    # 현재 구현의 시작 해시는 0이며, 후속 확장 시 사용자/집계 단위 체인으로 잇는다.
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
    # 일반 수신은 이 함수가 정합성 경계를 닫는다. 합성 데이터 묶음은 호출자가
    # 마지막에 한 번 commit하여 로그인 중 반복 왕복을 없앤다.
    if commit:
        await session.commit()
    elif not trusted_new_event:
        await session.flush()
    return transaction, run, candidates, False


async def get_replay_rows(
    session: AsyncSession, user_id: UUID
) -> list[tuple[BenefitCalculationRun, PaymentTransactionEvent]]:
    """고객 소유권 조건으로 최신 혜택 내역과 원거래를 함께 조회한다."""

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
    """한 고객의 계산원장과 카드별 근거를 도메인 결과로 복원한다."""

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
            intelligence_snapshot=_restore_intelligence_snapshot(entry.intelligence_snapshot),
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
