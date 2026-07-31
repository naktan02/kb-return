"""Outbox 메시지를 짧게 선점하고 독립 트랜잭션으로 처리하는 디스패처.

외부 API 호출 중에는 Outbox 행 잠금을 유지하지 않는다. 먼저 처리 임대를
확정하고 잠금을 해제한 뒤 업무를 실행하며, 프로세스가 중단되면 임대 만료 후 다른
워커가 같은 메시지를 다시 가져간다. 핸들러는 중복 실행을 전제로 작성한다.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from uuid import UUID

import structlog
from sqlalchemy import and_, or_, select

from app.core.config import Settings, get_settings
from app.infrastructure.db import SessionLocal
from app.infrastructure.models import OutboxMessage
from app.services.outbox_tasks import (
    OutboxTask,
    OutboxTaskError,
    UnsupportedOutboxEvent,
    execute_outbox_task,
)

logger = structlog.get_logger()

OUTBOX_BATCH_SIZE = 50
OUTBOX_MAX_ATTEMPTS = 8
OUTBOX_LEASE_SECONDS = 900
OUTBOX_IDLE_SECONDS = 2.0
OUTBOX_BUSY_SECONDS = 0.5


def _retry_delay_seconds(attempt_count: int) -> int:
    """짧은 장애는 빠르게 복구하되 최대 5분 이상 대기하지 않는다."""

    return min(300, 2**max(1, attempt_count))


async def _claim_due_tasks(
    *,
    limit: int = OUTBOX_BATCH_SIZE,
) -> list[OutboxTask]:
    """처리할 메시지를 임대 상태로 바꾸고 DB 잠금을 즉시 해제한다."""

    now = datetime.now(UTC)
    async with SessionLocal() as session:
        messages = (
            await session.scalars(
                select(OutboxMessage)
                .where(
                    or_(
                        and_(
                            OutboxMessage.status == "PENDING",
                            OutboxMessage.available_at <= now,
                        ),
                        and_(
                            OutboxMessage.status == "PROCESSING",
                            OutboxMessage.available_at <= now,
                        ),
                    )
                )
                .order_by(OutboxMessage.created_at)
                .limit(limit)
                .with_for_update(skip_locked=True)
            )
        ).all()
        tasks: list[OutboxTask] = []
        for message in messages:
            message.status = "PROCESSING"
            message.attempt_count += 1
            message.available_at = now + timedelta(seconds=OUTBOX_LEASE_SECONDS)
            tasks.append(
                OutboxTask(
                    message_id=message.id,
                    event_type=message.event_type,
                    payload=dict(message.payload),
                    attempt_count=message.attempt_count,
                )
            )
        await session.commit()
        return tasks


async def _mark_published(message_id: UUID) -> None:
    """업무 결과가 확정된 메시지만 최종 상태로 전환한다."""

    async with SessionLocal() as session:
        message = await session.get(OutboxMessage, message_id, with_for_update=True)
        if message is None or message.status != "PROCESSING":
            return
        message.status = "PUBLISHED"
        message.published_at = datetime.now(UTC)
        await session.commit()


async def _mark_failed(
    task: OutboxTask,
    *,
    retryable: bool,
) -> None:
    """재시도 가능성과 횟수에 따라 다음 실행 또는 운영 확인 상태를 정한다."""

    now = datetime.now(UTC)
    terminal = not retryable or task.attempt_count >= OUTBOX_MAX_ATTEMPTS
    async with SessionLocal() as session:
        message = await session.get(
            OutboxMessage,
            task.message_id,
            with_for_update=True,
        )
        if message is None or message.status != "PROCESSING":
            return
        message.status = "TERMINAL_FAILED" if terminal else "PENDING"
        message.available_at = (
            now
            if terminal
            else now + timedelta(seconds=_retry_delay_seconds(task.attempt_count))
        )
        await session.commit()
    # 반복 가능한 일시 오류를 매번 기록하지 않고, 사람이 확인해야 하는 상태만
    # 한 건으로 남긴다.
    if terminal:
        logger.error(
            "outbox_task_terminal_failed",
            message_id=str(task.message_id),
            event_type=task.event_type,
            attempt_count=task.attempt_count,
        )


async def _process_task(task: OutboxTask, settings: Settings) -> None:
    """업무 트랜잭션과 Outbox 상태 변경을 분리해 긴 행 잠금을 피한다."""

    try:
        async with SessionLocal() as session:
            await execute_outbox_task(task, session, settings)
            await session.commit()
        await _mark_published(task.message_id)
    except UnsupportedOutboxEvent:
        await _mark_failed(task, retryable=False)
    except OutboxTaskError:
        await _mark_failed(task, retryable=True)
    except Exception:
        # 예상하지 못한 구현 오류도 메시지를 잃지 않고 제한된 재시도 경로로 보낸다.
        await _mark_failed(task, retryable=True)


async def dispatch_once(settings: Settings | None = None) -> int:
    """현재 실행 가능한 묶음을 처리하고 선점 건수를 반환한다."""

    active_settings = settings or get_settings()
    tasks = await _claim_due_tasks()
    for task in tasks:
        await _process_task(task, active_settings)
    return len(tasks)


async def run_outbox_dispatcher() -> None:
    """Outbox 처리만 담당하는 독립 실행 루프."""

    settings = get_settings()
    while True:
        processed = await dispatch_once(settings)
        await asyncio.sleep(OUTBOX_BUSY_SECONDS if processed else OUTBOX_IDLE_SECONDS)


# 기존 실행 진입점과 운영 명령의 호환성을 유지한다.
run_worker = run_outbox_dispatcher
