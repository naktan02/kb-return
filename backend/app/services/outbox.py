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
    async with SessionLocal() as session:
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
                message.available_at = datetime.now(UTC) + timedelta(
                    seconds=min(300, 2**message.attempt_count)
                )
                if message.attempt_count >= 8:
                    message.status = "TERMINAL_FAILED"
                logger.exception("outbox_dispatch_failed", message_id=str(message.id))
        await session.commit()
        return len(messages)


async def run_worker() -> None:
    settings = get_settings()
    activity_checked_at = 0.0
    logger.info(
        "kbreturn_worker_started",
        synthetic_activity_enabled=settings.synthetic_activity_enabled,
    )
    while True:
        processed = await dispatch_once()
        loop_time = asyncio.get_running_loop().time()
        if (
            settings.synthetic_activity_enabled
            and loop_time - activity_checked_at >= 2
        ):
            try:
                await generate_synthetic_activity_once(settings)
            except Exception:
                logger.exception("synthetic_activity_cycle_failed")
            activity_checked_at = loop_time
        await asyncio.sleep(0.5 if processed else 2)
