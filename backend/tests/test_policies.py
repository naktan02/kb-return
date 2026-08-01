"""정책 카탈로그 동기화가 현재 조회값과 과거 버전을 함께 보존하는지 검증한다."""

from __future__ import annotations

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.domain.catalog import PolicyCatalog, get_catalog
from app.infrastructure.models import Base, CardPolicyVersion, CardProduct
from app.services.policies import synchronize_catalog


@pytest.mark.asyncio
async def test_catalog_correction_retires_previous_system_version() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    catalog = get_catalog()
    original = catalog.cards[0]
    corrected_fee = original.annual_fee_krw + 1_000
    corrected = original.model_copy(
        update={
            "policy_version": f"{original.policy_version}.correction",
            "annual_fee_krw": corrected_fee,
            "source_sha256": "a" * 64,
        }
    )
    corrected_catalog = PolicyCatalog([corrected, *catalog.cards[1:]])

    async with session_factory() as session:
        await synchronize_catalog(session, catalog)
        await synchronize_catalog(session, corrected_catalog)

        versions = list(
            (
                await session.scalars(
                    select(CardPolicyVersion)
                    .where(CardPolicyVersion.card_code == original.code)
                    .order_by(CardPolicyVersion.recorded_at)
                )
            ).all()
        )
        product = await session.get(CardProduct, original.code)

    assert len(versions) == 2
    assert versions[0].retired_at is not None
    assert versions[1].retired_at is None
    assert versions[1].policy_version == corrected.policy_version
    assert product is not None
    assert product.annual_fee_krw == corrected_fee
    await engine.dispose()
