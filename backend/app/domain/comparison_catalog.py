"""고객이 실제 사용한 타사 카드의 표시 정보를 제한적으로 관리한다.

타사 상품은 원 결제수단을 알아보기 쉽게 보여주는 용도일 뿐 추천 후보가 아니다.
공개 가능한 상품명과 공식 출처만 담고, 타사 혜택은 이 카탈로그에서 추정하지 않는다.
"""

from __future__ import annotations

import hashlib
import json
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, ConfigDict, HttpUrl

CATALOG_PATH = Path(__file__).resolve().parents[1] / "data" / "comparison_cards.json"
ALLOWED_ISSUERS = {"SAMSUNG_CARD", "SHINHAN_CARD"}


class ComparisonCardProduct(BaseModel):
    """Reference identity for a customer-owned non-KB payment instrument.

    Benefits are deliberately not modeled here. The immutable payment ledger's
    actual reward amount is the sole comparison value.
    """

    model_config = ConfigDict(frozen=True)

    code: str
    issuer_code: str
    issuer_name: str
    product_name: str
    card_type: str
    product_status: str
    policy_basis_date: str
    source_checked_at: str
    source_url: HttpUrl
    comparison_mode: str
    source_sha256: str = ""

    def public_view(self) -> dict[str, str | bool]:
        return {
            "issuer_code": self.issuer_code,
            "issuer_name": self.issuer_name,
            "product_code": self.code,
            "product_name": self.product_name,
            "display_name": self.product_name,
            "disclosure_scope": "CUSTOMER_OWNED_TRANSACTION",
            "benefits_inferred": False,
            "source_url": str(self.source_url),
        }


class ComparisonCardCatalog:
    def __init__(self, cards: list[ComparisonCardProduct]) -> None:
        self.cards = tuple(cards)
        self.by_code = {card.code: card for card in cards}
        if len(self.by_code) != len(cards):
            raise ValueError("비교 결제수단 마스터에 중복 상품 코드가 있습니다.")
        if not ALLOWED_ISSUERS.issubset({card.issuer_code for card in cards}):
            raise ValueError("삼성카드·신한카드 비교 상품이 모두 필요합니다.")
        if any(card.comparison_mode != "ACTUAL_REWARD_LEDGER_ONLY" for card in cards):
            raise ValueError("타사 카드 혜택 추정 모델은 등록할 수 없습니다.")

    @classmethod
    def load(cls, path: Path = CATALOG_PATH) -> ComparisonCardCatalog:
        raw_cards = json.loads(path.read_text(encoding="utf-8"))
        cards: list[ComparisonCardProduct] = []
        for raw in raw_cards:
            canonical = dict(raw)
            source_sha256 = hashlib.sha256(
                json.dumps(
                    canonical,
                    ensure_ascii=False,
                    sort_keys=True,
                    separators=(",", ":"),
                ).encode("utf-8")
            ).hexdigest()
            cards.append(
                ComparisonCardProduct.model_validate({**canonical, "source_sha256": source_sha256})
            )
        return cls(cards)

    @property
    def snapshot_id(self) -> str:
        payload = "|".join(
            f"{card.code}:{card.policy_basis_date}:{card.source_sha256}" for card in self.cards
        )
        return hashlib.sha256(payload.encode()).hexdigest()[:16]


def unknown_transaction_card(issuer_code: str) -> dict[str, str | bool | None]:
    issuer_names = {
        "SAMSUNG_CARD": "삼성카드",
        "SHINHAN_CARD": "신한카드",
        "KB_CARD": "KB국민카드",
    }
    issuer_name = issuer_names.get(issuer_code, "타사 카드")
    return {
        "issuer_code": issuer_code,
        "issuer_name": issuer_name,
        "product_code": None,
        "product_name": None,
        "display_name": issuer_name,
        "disclosure_scope": "CUSTOMER_OWNED_TRANSACTION",
        "benefits_inferred": False,
        "source_url": None,
    }


@lru_cache
def get_comparison_catalog() -> ComparisonCardCatalog:
    return ComparisonCardCatalog.load()
