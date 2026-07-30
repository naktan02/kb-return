"""여러 공공 가맹점 업종명이 안정적인 내부 분류로 합쳐지는지 검증한다."""

from app.domain.merchant_taxonomy import (
    MERCHANT_CATEGORIES,
    normalize_merchant_category,
)


def test_taxonomy_is_broad_unique_and_source_agnostic() -> None:
    codes = [category.code for category in MERCHANT_CATEGORIES]
    assert len(codes) >= 21
    assert len(codes) == len(set(codes))
    assert normalize_merchant_category("food", "쉐이크쉑 강남점") == (
        "food",
        "음식점",
    )
    assert normalize_merchant_category("커피전문점", "스타벅스") == ("cafe", "카페")
    assert normalize_merchant_category("의료", "연세의원") == (
        "healthcare",
        "병원·약국",
    )
    assert normalize_merchant_category("동물병원", "유진동물병원") == (
        "pets",
        "반려동물",
    )
    assert normalize_merchant_category("헬스장", "여의도 피트니스") == (
        "sports",
        "스포츠·운동",
    )
    assert normalize_merchant_category("unknown", "알 수 없는 가맹점") == (
        "local",
        "지역 가맹점",
    )
