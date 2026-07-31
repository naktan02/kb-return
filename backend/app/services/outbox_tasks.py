"""Outbox 이벤트 유형별 후속 업무를 실행하는 명시적 디스패치 경계.

행 선점과 재시도 상태 관리는 ``outbox`` 모듈이 맡고, 이 모듈은 이미 선점된
메시지 한 건의 업무만 처리한다. 새로운 이벤트를 추가할 때 무조건 이 허용 목록에
핸들러를 등록해야 하므로 알 수 없는 이벤트가 성공 처리되는 일을 막는다.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.infrastructure.models import PaymentTransactionCurrent
from app.services.public_merchants import synchronize_scope


class OutboxTaskError(RuntimeError):
    """후속 업무가 완료되지 않았음을 나타내는 기본 오류."""

    retryable = True


class UnsupportedOutboxEvent(OutboxTaskError):
    """코드에 등록되지 않은 이벤트는 재시도 없이 운영 확인 대상으로 보낸다."""

    retryable = False


@dataclass(frozen=True)
class OutboxTask:
    """DB 잠금과 무관하게 처리할 수 있는 Outbox 작업 스냅샷."""

    message_id: UUID
    event_type: str
    payload: dict[str, Any]
    attempt_count: int


async def _handle_merchant_sync(
    task: OutboxTask,
    session: AsyncSession,
    settings: Settings,
) -> None:
    payload = task.payload
    for emd_code in payload["emd_codes"]:
        run = await synchronize_scope(
            session,
            settings,
            provider_code=payload["provider_code"],
            criterion_date=payload["criterion_date"],
            emd_code=emd_code,
            per_page=payload["per_page"],
            max_pages=payload["max_pages"],
        )
        if run.state != "COMPLETED":
            raise OutboxTaskError(
                f"merchant synchronization failed for scope {emd_code}"
            )


async def _handle_replay_calculated(
    task: OutboxTask,
    session: AsyncSession,
    _: Settings,
) -> None:
    transaction_id = UUID(str(task.payload["transaction_current_id"]))
    transaction = await session.get(PaymentTransactionCurrent, transaction_id)
    if transaction is None:
        raise OutboxTaskError("calculated transaction projection was not found")
    if transaction.processing_state == "CALCULATED":
        transaction.processing_state = "NOTIFIED"


_HANDLERS = {
    "KOMSCO_MERCHANT_SYNC_REQUESTED": _handle_merchant_sync,
    "BENEFIT_REPLAY_CALCULATED": _handle_replay_calculated,
}


async def execute_outbox_task(
    task: OutboxTask,
    session: AsyncSession,
    settings: Settings,
) -> None:
    """등록된 이벤트 핸들러 하나를 실행하고 같은 세션에서 결과를 확정한다."""

    handler = _HANDLERS.get(task.event_type)
    if handler is None:
        raise UnsupportedOutboxEvent(
            f"unsupported outbox event type: {task.event_type}"
        )
    await handler(task, session, settings)
