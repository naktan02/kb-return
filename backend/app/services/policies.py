from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.catalog import PolicyCatalog
from app.infrastructure.models import CardPolicyVersion, CardProduct


async def synchronize_catalog(session: AsyncSession, catalog: PolicyCatalog) -> None:
    existing = set((await session.scalars(select(CardProduct.code))).all())
    for card in catalog.cards:
        if card.code not in existing:
            session.add(
                CardProduct(
                    code=card.code,
                    name=card.name,
                    card_type=card.card_type,
                    annual_fee_krw=card.annual_fee_krw,
                    recommendation_eligible=card.recommendation_eligible,
                    official_application_url=card.source_url,
                )
            )
            await session.flush()
        version_exists = await session.scalar(
            select(CardPolicyVersion.id).where(
                CardPolicyVersion.card_code == card.code,
                CardPolicyVersion.policy_version == card.policy_version,
            )
        )
        if version_exists is None:
            session.add(
                CardPolicyVersion(
                    card_code=card.code,
                    policy_version=card.policy_version,
                    effective_from=datetime.fromisoformat(card.effective_from).replace(tzinfo=UTC),
                    effective_to=None,
                    retired_at=None,
                    policy_document=card.model_dump(mode="json"),
                    source_url=card.source_url,
                    source_sha256=card.source_sha256,
                    source_checked_at=datetime.fromisoformat(card.source_checked_at).replace(
                        tzinfo=UTC
                    ),
                )
            )
    await session.commit()
