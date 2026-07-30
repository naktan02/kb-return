"""DB에 확정된 Outbox 메시지와 합성 소비 활동을 처리하는 워커.

여러 워커가 동시에 실행돼도 같은 행을 가져가지 않도록 잠금 건너뛰기를 사용한다.
실패는 제한된 지수형 대기로 재시도하고, 반복 실패는 운영 확인 상태로 남긴다.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from uuid import UUID

import structlog
from sqlalchemy import select

from app.core.config import get_settings
from app.infrastructure.db import SessionLocal
from app.infrastructure.models import OutboxMessage, PaymentTransactionCurrent
from app.services.public_merchants import synchronize_scope
from app.services.synthetic_activity import generate_synthetic_activity_once

logger = structlog.get_logger()


async def dispatch_once() -> int:
    """처리 가능한 Outbox를 한 묶음 잠그고 상태를 확정한다."""

    async with SessionLocal() as session:
        # SKIP LOCKED 덕분에 여러 워커가 같은 메시지를 기다리지 않고 서로 다른
        # 행을 가져간다. 오래된 메시지부터 제한된 묶음으로 처리해 기아를 막는다.
        messages = (
            await session.scalars(
                select(OutboxMessage)
                .where(
                    OutboxMessage.status == "PENDING",
                    OutboxMessage.available_at <= datetime.now(UTC),
                )
                .order_by(OutboxMessage.created_at)
                .limit(50)
                .with_for_update(skip_locked=True)
            )
        ).all()
        for message in messages:
            try:
                if message.event_type == "KOMSCO_MERCHANT_SYNC_REQUESTED":
                    # 법정동별 호출은 한 Outbox 작업 안에서 순차 실행한다. 각 범위의
                    # 실행 결과는 별도 sync run으로 남아 부분 실패 위치를 찾을 수 있다.
                    payload = message.payload
                    for emd_code in payload["emd_codes"]:
                        await synchronize_scope(
                            session,
                            get_settings(),
                            provider_code=payload["provider_code"],
                            criterion_date=payload["criterion_date"],
                            emd_code=emd_code,
                            per_page=payload["per_page"],
                            max_pages=payload["max_pages"],
                        )
                message.status = "PUBLISHED"
                message.published_at = datetime.now(UTC)
                message.attempt_count += 1
                if message.event_type == "BENEFIT_REPLAY_CALCULATED":
                    transaction_current = await session.get(
                        PaymentTransactionCurrent,
                        UUID(message.payload["transaction_current_id"]),
                    )
                    if (
                        transaction_current is not None
                        and transaction_current.processing_state == "CALCULATED"
                    ):
                        transaction_current.processing_state = "NOTIFIED"
            except Exception:
                message.attempt_count += 1
                # 짧은 장애에는 빠르게 재시도하되 최대 5분으로 제한한다. 8회 실패
                # 이후에도 행을 삭제하지 않아 운영자가 원인과 payload를 확인할 수 있다.
                message.available_at = datetime.now(UTC) + timedelta(
                    seconds=min(300, 2**message.attempt_count)
                )
                if message.attempt_count >= 8:
                    message.status = "TERMINAL_FAILED"
                logger.exception("outbox_dispatch_failed", message_id=str(message.id))
        await session.commit()
        return len(messages)


async def run_worker() -> None:
    """Outbox 전달과 합성 활동 생성을 하나의 가벼운 워커 루프로 운용한다."""

    settings = get_settings()
    activity_checked_at = 0.0
    logger.info(
        "kbreturn_worker_started",
        synthetic_activity_enabled=settings.synthetic_activity_enabled,
    )
    while True:
        processed = await dispatch_once()
        loop_time = asyncio.get_running_loop().time()
        # 월간 일정은 설정된 간격으로 도래 여부만 확인한다. 같은 날짜 일정에는
        # 고정 업무키가 있어 반복 확인하거나 워커가 재시작돼도 결제가 늘지 않는다.
        if (
            settings.synthetic_activity_enabled
            and loop_time - activity_checked_at >= settings.synthetic_activity_interval_seconds
        ):
            try:
                await generate_synthetic_activity_once(settings)
            except Exception:
                logger.exception("synthetic_activity_cycle_failed")
            activity_checked_at = loop_time
        await asyncio.sleep(0.5 if processed else 2)
