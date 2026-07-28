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
                    place.display_name = normalized["merchant_name"]
                    place.normalized_address = normalized["normalized_address"]
                    place.merchant_category = (
                        normalized["merchant_category"] or place.merchant_category
                    )
                    place.latitude = normalized["latitude"] or place.latitude
                    place.longitude = normalized["longitude"] or place.longitude
                    place.provenance = [*place.provenance[-9:], provenance_item]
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
