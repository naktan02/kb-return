from __future__ import annotations

import hashlib
import json
from functools import lru_cache
from pathlib import Path

from app.domain.types import CardPolicy

CATALOG_PATH = Path(__file__).resolve().parents[1] / "data" / "kb_cards.json"


class PolicyCatalog:
    def __init__(self, cards: list[CardPolicy]) -> None:
        self.cards = tuple(cards)
        self.by_code = {card.code: card for card in cards}
        if len(cards) < 30 or len(self.by_code) != len(cards):
            raise ValueError("KB Re:Turn 정책 카탈로그는 중복 없이 최소 30종이어야 합니다.")
        if any(not card.code.startswith("KB-") for card in cards):
            raise ValueError("비KB 상품은 정책 카탈로그에 등록할 수 없습니다.")

    @classmethod
    def load(cls, path: Path = CATALOG_PATH) -> PolicyCatalog:
        raw_cards = json.loads(path.read_text(encoding="utf-8"))
        cards: list[CardPolicy] = []
        for raw in raw_cards:
            canonical = dict(raw)
            canonical.pop("source_sha256", None)
            raw["source_sha256"] = hashlib.sha256(
                json.dumps(
                    canonical,
                    ensure_ascii=False,
                    sort_keys=True,
                    separators=(",", ":"),
                ).encode("utf-8")
            ).hexdigest()
            cards.append(CardPolicy.model_validate(raw))
        return cls(cards)

    @property
    def snapshot_id(self) -> str:
        payload = "|".join(
            f"{card.code}:{card.policy_version}:{card.source_sha256}" for card in self.cards
        )
        return hashlib.sha256(payload.encode()).hexdigest()[:16]


@lru_cache
def get_catalog() -> PolicyCatalog:
    return PolicyCatalog.load()
