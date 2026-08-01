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
    """파일 카탈로그의 상품 투영과 새 정책버전을 DB에 반영한다.

    정책 정정은 과거 행을 덮어쓰지 않는다. 기존 시스템 버전의 ``retired_at``을
    닫고 같은 유효기간의 새 행을 추가해, 당시 계산과 현재 검수본을 모두 보존한다.
    """

    products = {
        product.code: product
        for product in (await session.scalars(select(CardProduct))).all()
    }
    for card in catalog.cards:
        product = products.get(card.code)
        if product is None:
            product = CardProduct(
                code=card.code,
                name=card.name,
                card_type=card.card_type,
                annual_fee_krw=card.annual_fee_krw,
                recommendation_eligible=card.recommendation_eligible,
                official_application_url=card.source_url,
            )
            session.add(product)
            products[card.code] = product
            await session.flush()
        else:
            # 상품 테이블은 현재 조회를 위한 투영이므로 최신 검수값으로 맞춘다.
            # 계산 재현에 필요한 과거 값은 아래 정책버전 행에 그대로 남는다.
            product.name = card.name
            product.card_type = card.card_type
            product.annual_fee_krw = card.annual_fee_krw
            product.recommendation_eligible = card.recommendation_eligible
            product.official_application_url = card.source_url

        version_exists = await session.scalar(
            select(CardPolicyVersion.id).where(
                CardPolicyVersion.card_code == card.code,
                CardPolicyVersion.policy_version == card.policy_version,
            )
        )
        if version_exists is None:
            # 같은 버전의 내용을 UPDATE하지 않는다. 정책 정정은 새 policy_version을
            # 발행해야 과거 계산이 참조한 원문과 해시가 보존된다.
            recorded_at = datetime.now(UTC)
            active_versions = (
                await session.scalars(
                    select(CardPolicyVersion).where(
                        CardPolicyVersion.card_code == card.code,
                        CardPolicyVersion.retired_at.is_(None),
                    )
                )
            ).all()
            for active_version in active_versions:
                active_version.retired_at = recorded_at
            if active_versions:
                # 중복 기간 제약이 새 행 INSERT보다 먼저 기존 시스템 기간의 종료를
                # 확인할 수 있도록 UPDATE를 명시적으로 flush한다.
                await session.flush()
            session.add(
                CardPolicyVersion(
                    card_code=card.code,
                    policy_version=card.policy_version,
                    effective_from=datetime.fromisoformat(card.effective_from).replace(tzinfo=UTC),
                    effective_to=None,
                    recorded_at=recorded_at,
                    retired_at=None,
                    policy_document=card.model_dump(mode="json"),
                    source_url=card.source_url,
                    source_sha256=card.source_sha256,
                    source_checked_at=datetime.fromisoformat(card.source_checked_at).replace(
                        tzinfo=UTC
                    ),
                )
            )
            await session.flush()
    await session.commit()
