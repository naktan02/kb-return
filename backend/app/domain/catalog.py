"""검수된 KB국민카드 정책 시드를 읽기 전용 카탈로그로 제공한다.

런타임 웹 수집 결과로 정책이 바뀌지 않도록 배포 산출물의 JSON만 읽는다. 전체
정책을 정규 직렬화한 해시는 계산 결과가 어떤 정책 묶음을 사용했는지 식별한다.
"""

from __future__ import annotations

import hashlib
import json
from functools import lru_cache
from pathlib import Path

from app.domain.types import CardPolicy

CATALOG_PATH = Path(__file__).resolve().parents[1] / "data" / "kb_cards.json"


class PolicyCatalog:
    """중복 없는 KB 상품 코드와 배포 정책 스냅샷."""

    def __init__(self, cards: list[CardPolicy]) -> None:
        self.cards = tuple(cards)
        self.by_code = {card.code: card for card in cards}
        if len(cards) < 30 or len(self.by_code) != len(cards):
            raise ValueError("KB Re:Turn 정책 카탈로그는 중복 없이 최소 30종이어야 합니다.")
        if any(not card.code.startswith("KB-") for card in cards):
            raise ValueError("비KB 상품은 정책 카탈로그에 등록할 수 없습니다.")

    @classmethod
    def load(cls, path: Path = CATALOG_PATH) -> PolicyCatalog:
        """정책 JSON을 검증하고 상품별 원문 해시를 다시 계산한다."""

        raw_cards = json.loads(path.read_text(encoding="utf-8"))
        cards: list[CardPolicy] = []
        for raw in raw_cards:
            # 과거 시드는 하나의 제외 목록을 실적·혜택에 함께 사용했다. 명시적인
            # 혜택 제외가 없는 정책만 기존 값으로 보완하고, 신규 검수 정책은 두
            # 조건을 독립적으로 기록할 수 있게 한다.
            raw.setdefault(
                "benefit_exclusions",
                list(raw.get("performance_exclusions", [])),
            )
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
        """상품 코드·정책버전·원문 해시 전체를 대표하는 짧은 식별자."""

        payload = "|".join(
            f"{card.code}:{card.policy_version}:{card.source_sha256}" for card in self.cards
        )
        return hashlib.sha256(payload.encode()).hexdigest()[:16]


@lru_cache
def get_catalog() -> PolicyCatalog:
    """프로세스 안에서 하나의 불변 카탈로그 인스턴스를 공유한다."""

    return PolicyCatalog.load()
