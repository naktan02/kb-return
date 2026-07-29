"""컨테이너에서 Outbox 워커를 시작하는 최소 실행 진입점."""

import asyncio

from app.services.outbox import run_worker

if __name__ == "__main__":
    asyncio.run(run_worker())
