"""공식 상품 목록과 계산 정책 카탈로그를 분리해 제공한다.

상품 목록은 카드명·제휴코드·이미지처럼 공식 페이지에서 확인한 식별정보를 담고,
정책 카탈로그는 거래 혜택을 재현할 수 있을 만큼 검수된 상품만 담는다. 두 범위를
합치되 ``calculation_ready``를 경계로 두어, 상품 탐색 범위가 넓어져도 검수되지
않은 혜택이나 연회비가 계산 결과에 들어가지 않게 한다.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from functools import lru_cache
from pathlib import Path

from app.domain.catalog import PolicyCatalog, get_catalog

PRODUCT_CATALOG_PATH = (
    Path(__file__).resolve().parents[1] / "data" / "kb_product_catalog.json"
)
ACCENT_PALETTE = (
    "#FFBC00",
    "#F0A900",
    "#6B6257",
    "#587B76",
    "#786B9B",
    "#B75C4A",
    "#3F6B9A",
    "#7A8348",
)


def _normalized_name(value: str) -> str:
    """표기 공백·괄호 차이만 제거하고 상품명 자체는 보존한다."""

    return re.sub(r"[^0-9a-z가-힣℃+]", "", value.casefold())


def _policy_search_terms(policy) -> tuple[str, ...]:
    """검수된 혜택명과 가맹점명을 상품 검색용 색인으로 펼친다."""

    terms = [*policy.tags]
    for rule in policy.rules:
        terms.extend((rule.label, *rule.merchant_names, *rule.categories))
    return tuple(dict.fromkeys(term for term in terms if term))


def _cooperation_code(source_url: str) -> str | None:
    match = re.search(r"[?&]cooperationcode=([0-9]+)", source_url, re.IGNORECASE)
    return match.group(1) if match is not None else None


def _product_detail_url(official_code: str) -> str:
    return (
        "https://card.kbcard.com/CRD/DVIEW/"
        f"HCAMCXPRICAC0076?mainCC=a&cooperationcode={official_code}"
    )


@dataclass(frozen=True)
class CardProductProfile:
    """사용자 탐색에 공개할 상품 프로필과 계산 가능 상태."""

    code: str
    official_product_code: str | None
    name: str
    card_type: str
    annual_fee_krw: int | None
    description: str
    accent: str
    tags: tuple[str, ...]
    search_terms: tuple[str, ...]
    source_url: str
    application_url: str
    source_checked_at: str
    image_url: str | None
    calculation_ready: bool
    recommendation_eligible: bool
    policy_version: str | None
    source_sha256: str | None

    def public_view(self) -> dict:
        return {
            **asdict(self),
            "tags": list(self.tags),
            "search_terms": list(self.search_terms),
        }


class ProductCatalog:
    """공식 상품 스냅샷과 검수 정책을 중복 없이 결합한 읽기 모델."""

    def __init__(self, products: list[CardProductProfile]) -> None:
        self.products = tuple(products)
        self.by_code = {product.code: product for product in products}
        if len(self.products) != len(self.by_code):
            raise ValueError("카드 상품 코드는 중복될 수 없습니다.")
        if any(not product.code.startswith("KB-") for product in products):
            raise ValueError("KB 상품 카탈로그에는 KB 상품만 등록할 수 있습니다.")

    @classmethod
    def load(
        cls,
        path: Path = PRODUCT_CATALOG_PATH,
        policies: PolicyCatalog | None = None,
    ) -> ProductCatalog:
        active_policies = policies or get_catalog()
        raw = json.loads(path.read_text(encoding="utf-8"))
        checked_at = str(raw["source_checked_at"])
        policies_by_name = {
            _normalized_name(policy.name): policy for policy in active_policies.cards
        }
        matched_policy_codes: set[str] = set()
        profiles: list[CardProductProfile] = []

        for official_code, name, card_type, image_url, benefit_summary in raw["products"]:
            policy = policies_by_name.get(_normalized_name(name))
            if policy is not None:
                matched_policy_codes.add(policy.code)
            profile_code = policy.code if policy is not None else f"KB-PRODUCT-{official_code}"
            detail_url = _product_detail_url(official_code)
            profiles.append(
                CardProductProfile(
                    code=profile_code,
                    official_product_code=official_code,
                    name=policy.name if policy is not None else name,
                    card_type=policy.card_type if policy is not None else card_type,
                    annual_fee_krw=policy.annual_fee_krw if policy is not None else None,
                    description=(
                        policy.description
                        if policy is not None
                        else benefit_summary or "상품별 혜택과 이용 조건을 확인할 수 있어요."
                    ),
                    accent=(
                        policy.accent
                        if policy is not None
                        else ACCENT_PALETTE[int(official_code) % len(ACCENT_PALETTE)]
                    ),
                    tags=(
                        tuple(policy.tags)
                        if policy is not None
                        else ("KB국민카드", "체크" if card_type == "CHECK" else "신용")
                    ),
                    search_terms=(
                        _policy_search_terms(policy)
                        if policy is not None
                        else tuple(term for term in (name, benefit_summary) if term)
                    ),
                    source_url=policy.source_url if policy is not None else detail_url,
                    application_url=detail_url,
                    source_checked_at=checked_at,
                    image_url=image_url,
                    calculation_ready=policy is not None,
                    recommendation_eligible=(
                        policy.recommendation_eligible if policy is not None else False
                    ),
                    policy_version=policy.policy_version if policy is not None else None,
                    source_sha256=policy.source_sha256 if policy is not None else None,
                )
            )

        # 공식 목록의 첫 조회 범위에 없더라도 이미 검수된 정책 상품은 탐색에서
        # 사라지면 안 된다. 로컬 이미지와 정책 원문을 이용한 프로필로 보완한다.
        for policy in active_policies.cards:
            if policy.code in matched_policy_codes:
                continue
            official_code = _cooperation_code(policy.source_url)
            profiles.append(
                CardProductProfile(
                    code=policy.code,
                    official_product_code=official_code,
                    name=policy.name,
                    card_type=policy.card_type,
                    annual_fee_krw=policy.annual_fee_krw,
                    description=policy.description,
                    accent=policy.accent,
                    tags=tuple(policy.tags),
                    search_terms=_policy_search_terms(policy),
                    source_url=policy.source_url,
                    application_url=(
                        _product_detail_url(official_code)
                        if official_code is not None
                        else policy.source_url
                    ),
                    source_checked_at=policy.source_checked_at,
                    image_url=None,
                    calculation_ready=True,
                    recommendation_eligible=policy.recommendation_eligible,
                    policy_version=policy.policy_version,
                    source_sha256=policy.source_sha256,
                )
            )

        # 계산 가능한 상품을 먼저 보여주되 그 안에서는 카드 구분과 이름을
        # 안정화 키로 사용한다. 배포마다 목록 순서가 흔들리지 않는다.
        profiles.sort(
            key=lambda item: (
                not item.calculation_ready,
                item.card_type != "CREDIT",
                item.name.casefold(),
                item.code,
            )
        )
        return cls(profiles)

    @property
    def calculation_ready_count(self) -> int:
        return sum(product.calculation_ready for product in self.products)


@lru_cache
def get_product_catalog() -> ProductCatalog:
    return ProductCatalog.load()
