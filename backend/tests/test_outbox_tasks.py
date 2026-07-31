"""Outbox 작업 등록 경계와 재시도 정책을 검증한다."""

from uuid import uuid4

import pytest

from app.core.config import Settings
from app.services.outbox import _retry_delay_seconds
from app.services.outbox_tasks import (
    OutboxTask,
    UnsupportedOutboxEvent,
    execute_outbox_task,
)


def test_retry_delay_is_bounded() -> None:
    assert _retry_delay_seconds(1) == 2
    assert _retry_delay_seconds(4) == 16
    assert _retry_delay_seconds(20) == 300


@pytest.mark.asyncio
async def test_unknown_event_is_not_silently_published() -> None:
    task = OutboxTask(
        message_id=uuid4(),
        event_type="UNKNOWN_EVENT",
        payload={},
        attempt_count=1,
    )

    with pytest.raises(UnsupportedOutboxEvent):
        await execute_outbox_task(task, object(), Settings())  # type: ignore[arg-type]
