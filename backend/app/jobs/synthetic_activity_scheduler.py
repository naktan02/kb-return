"""합성 소비 일정만 담당하는 독립 스케줄 루프.

Outbox 전달 규칙과 합성 활동의 시간 정책을 섞지 않는다. 합성 활동이 꺼진 환경은
낮은 빈도로 설정을 확인하고, 활성 환경은 정해진 간격마다 도래한 일정만 생성한다.
"""

from __future__ import annotations

import asyncio
from contextlib import suppress

from app.core.config import get_settings
from app.services.synthetic_activity import generate_synthetic_activity_once

DISABLED_CHECK_SECONDS = 30.0


async def run_synthetic_activity_scheduler() -> None:
    """활성화된 환경에서만 월간 합성 소비 일정을 보충한다."""

    settings = get_settings()
    while True:
        if settings.synthetic_activity_enabled:
            # 다음 주기에 동일 업무키로 다시 확인하므로 일시 오류가 워커 전체를
            # 종료시키지 않게 한다.
            with suppress(Exception):
                await generate_synthetic_activity_once(settings)
            await asyncio.sleep(settings.synthetic_activity_interval_seconds)
        else:
            await asyncio.sleep(DISABLED_CHECK_SECONDS)
