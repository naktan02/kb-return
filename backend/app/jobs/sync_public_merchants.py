"""공공 가맹점 동기화를 운영자가 직접 실행할 때 사용하는 작업 진입점."""

from __future__ import annotations

import asyncio

from app.core.config import get_settings
from app.infrastructure.db import SessionLocal
from app.services.public_merchants import synchronize_scope


async def main() -> None:
    settings = get_settings()
    if not settings.komsco_sync_enabled:
        raise SystemExit("KOMSCO_SYNC_ENABLED=true가 필요합니다.")
    async with SessionLocal() as session:
        for emd_code in settings.komsco_emd_code_list:
            run = await synchronize_scope(
                session,
                settings,
                provider_code=settings.komsco_sync_provider_code,
                criterion_date=settings.komsco_sync_criterion_date,
                emd_code=emd_code,
                per_page=settings.komsco_sync_per_page,
                max_pages=settings.komsco_sync_max_pages,
            )
            if run.state != "COMPLETED":
                raise SystemExit(f"동기화 실패: {run.id} {run.error_code}")


if __name__ == "__main__":
    asyncio.run(main())
