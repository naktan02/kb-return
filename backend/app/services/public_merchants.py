"""기준일·법정동 범위별 공공 가맹점 데이터를 검증하고 저장한다.

외부 페이지를 모두 받은 뒤 행별 해시로 신규·변경을 구분한다. 좌표가 없는 원천
레코드도 출처 원장에는 보존하되, 지도 화면에는 위치가 검증된 가맹점만 제공한다.
"""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.infrastructure.komsco import (
    KomscoCardFranchiseGateway,
    normalize_public_record,
)
from app.infrastructure.models import (
    MerchantPlace,
    PublicMerchantRecord,
    PublicMerchantSyncRun,
)

logger = structlog.get_logger()
SOURCE_NAME = "KOMSCO_CARD_FRANCHISES_V3"


async def synchronize_scope(
    session: AsyncSession,
    settings: Settings,
    *,
    provider_code: str,
    criterion_date: str,
    emd_code: str,
    per_page: int,
    max_pages: int,
) -> PublicMerchantSyncRun:
    """한 제공기관·기준일·법정동 범위를 페이지 끝까지 동기화한다."""

    # 실행 행을 먼저 commit해 외부 API가 오래 걸리거나 실패해도 시작 사실과
    # 범위를 운영 화면에서 확인할 수 있게 한다.
    run = PublicMerchantSyncRun(
        provider_code=provider_code,
        criterion_date=criterion_date,
        emd_code=emd_code,
        state="RUNNING",
    )
    session.add(run)
    await session.commit()
    await session.refresh(run)

    gateway = KomscoCardFranchiseGateway(settings)
    response_hashes: list[str] = []
    try:
        for page_number in range(1, max_pages + 1):
            page = await gateway.fetch_page(
                page=page_number,
                per_page=per_page,
                provider_code=provider_code,
                criterion_date=criterion_date,
                emd_code=emd_code,
            )
            run.requested_pages += 1
            run.received_rows += len(page.records)
            run.response_total_count = page.total_count
            response_hashes.append(page.response_hash)

            for raw_record in page.records:
                # 정규화 단계에서 필수 식별정보가 없는 행을 제외하고 전화번호를
                # 마스킹한다. 원문은 재현을 위해 보관하되 별도 해시도 함께 저장한다.
                normalized = normalize_public_record(
                    raw_record,
                    provider_code=provider_code,
                    criterion_date=criterion_date,
                    emd_code=emd_code,
                )
                if normalized is None:
                    run.rejected_rows += 1
                    continue
                existing = await session.scalar(
                    select(PublicMerchantRecord).where(
                        PublicMerchantRecord.source_name == SOURCE_NAME,
                        PublicMerchantRecord.source_record_key == normalized["source_record_key"],
                    )
                )
                if existing is None:
                    session.add(
                        PublicMerchantRecord(
                            sync_run_id=run.id,
                            source_name=SOURCE_NAME,
                            source_record_key=normalized["source_record_key"],
                            provider_code=provider_code,
                            criterion_date=criterion_date,
                            emd_code=emd_code,
                            merchant_name=normalized["merchant_name"],
                            road_address=normalized["road_address"],
                            lot_address=normalized["lot_address"],
                            merchant_category=normalized["merchant_category"],
                            phone_number_masked=normalized["phone_number_masked"],
                            latitude=normalized["latitude"],
                            longitude=normalized["longitude"],
                            raw_payload=normalized["raw_payload"],
                            raw_payload_hash=normalized["raw_payload_hash"],
                        )
                    )
                    run.inserted_rows += 1
                else:
                    # 같은 원천 레코드를 다시 관측했을 때 원문 원장을 불필요하게
                    # 복제하지 않고 마지막 관측 시각만 갱신한다.
                    existing.last_seen_at = datetime.now(UTC)
                    existing.sync_run_id = run.id
                    run.updated_rows += 1

                place = await session.scalar(
                    select(MerchantPlace).where(
                        MerchantPlace.canonical_key == normalized["canonical_key"]
                    )
                )
                provenance_item = {
                    "source": SOURCE_NAME,
                    "source_record_key": normalized["source_record_key"],
                    "criterion_date": criterion_date,
                    "observed_at": datetime.now(UTC).isoformat(),
                }
                if place is None:
                    session.add(
                        MerchantPlace(
                            canonical_key=normalized["canonical_key"],
                            display_name=normalized["merchant_name"],
                            normalized_address=normalized["normalized_address"],
                            emd_code=emd_code,
                            merchant_category=normalized["merchant_category"],
                            latitude=normalized["latitude"],
                            longitude=normalized["longitude"],
                            source_priority=60,
                            provenance=[provenance_item],
                        )
                    )
                else:
                    # 지도 조회용 가맹점은 최신 비어 있지 않은 값으로 보완한다.
                    # 최근 10개 출처 이력만 유지해 행 크기가 무한히 커지지 않게 한다.
                    place.display_name = normalized["merchant_name"]
                    place.normalized_address = normalized["normalized_address"]
                    place.merchant_category = (
                        normalized["merchant_category"] or place.merchant_category
                    )
                    place.latitude = normalized["latitude"] or place.latitude
                    place.longitude = normalized["longitude"] or place.longitude
                    place.provenance = [*place.provenance[-9:], provenance_item]
            # 페이지 단위로 확정해 큰 지역의 동기화가 한 트랜잭션에 오래 잠기지
            # 않게 한다. sync run의 건수로 어느 페이지까지 처리됐는지 추적한다.
            await session.commit()
            if not page.records or page_number * per_page >= page.total_count:
                break

        run.response_hash = hashlib.sha256("|".join(response_hashes).encode()).hexdigest()
        run.state = "COMPLETED"
        run.completed_at = datetime.now(UTC)
        await session.commit()
        logger.info(
            "komsco_sync_completed",
            sync_run_id=str(run.id),
            provider_code=provider_code,
            criterion_date=criterion_date,
            emd_code=emd_code,
            received_rows=run.received_rows,
            inserted_rows=run.inserted_rows,
            updated_rows=run.updated_rows,
            rejected_rows=run.rejected_rows,
        )
    except Exception as exc:
        run.state = "FAILED"
        run.error_code = type(exc).__name__
        run.error_message = str(exc)[:500]
        run.completed_at = datetime.now(UTC)
        await session.commit()
        logger.exception(
            "komsco_sync_failed",
            sync_run_id=str(run.id),
            provider_code=provider_code,
            criterion_date=criterion_date,
            emd_code=emd_code,
        )
    return run
