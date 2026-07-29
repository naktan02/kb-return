"""배포된 정책 카탈로그를 DB 조회용 상품·버전 테이블에 동기화한다.

계산의 기준은 파일 스냅샷이며 DB는 검색과 출처 확인을 위한 투영이다. 기존
정책버전의 원문 해시를 바꾸지 않고 새 버전을 추가하는 방식을 유지한다.
"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.catalog import PolicyCatalog
from app.infrastructure.models import CardPolicyVersion, CardProduct


async def synchronize_catalog(session: AsyncSession, catalog: PolicyCatalog) -> None:
    """파일 카탈로그에만 있는 상품과 정책버전을 DB에 추가한다."""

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
            # 같은 버전의 내용을 UPDATE하지 않는다. 정책 정정은 새 policy_version을
            # 발행해야 과거 계산이 참조한 원문과 해시가 보존된다.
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
