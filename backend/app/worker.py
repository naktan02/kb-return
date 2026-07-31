"""서로 독립된 후속작업 루프를 조립하는 워커 실행 진입점."""

import asyncio

from app.jobs.synthetic_activity_scheduler import (
    run_synthetic_activity_scheduler,
)
from app.services.outbox import run_outbox_dispatcher


async def run_worker_runtime() -> None:
    """Outbox 전달과 합성 일정을 독립 태스크로 실행한다."""

    async with asyncio.TaskGroup() as group:
        group.create_task(run_outbox_dispatcher(), name="outbox-dispatcher")
        group.create_task(
            run_synthetic_activity_scheduler(),
            name="synthetic-activity-scheduler",
        )

if __name__ == "__main__":
    asyncio.run(run_worker_runtime())
