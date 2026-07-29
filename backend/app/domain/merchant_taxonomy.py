from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class MerchantCategory:
    code: str
    label: str
    keywords: tuple[str, ...]


# KOMSCO and CardPicker source labels are both normalized through this ordered
# taxonomy before filtering or benefit calculation.
MERCHANT_CATEGORIES = (
    MerchantCategory("cafe", "카페", ("카페", "커피", "coffee")),
    MerchantCategory("convenience", "편의점", ("편의점", "cu ", "gs25", "세븐일레븐")),
    MerchantCategory("bakery", "베이커리", ("베이커리", "제과", "제빵", "빵집")),
    MerchantCategory("delivery", "배달", ("배달", "딜리버리")),
    MerchantCategory("food", "음식점", ("음식", "식당", "한식", "중식", "일식", "분식")),
    MerchantCategory("grocery", "마트", ("마트", "슈퍼", "식료")),
    MerchantCategory("healthcare", "병원·약국", ("병원", "의원", "약국", "의료")),
    MerchantCategory("beauty", "뷰티", ("미용", "헤어", "네일", "뷰티")),
    MerchantCategory("gas", "주유", ("주유", "충전소", "에너지")),
    MerchantCategory("education", "교육", ("학원", "교육", "학교")),
    MerchantCategory("accommodation", "숙박", ("호텔", "숙박", "펜션", "모텔")),
    MerchantCategory("leisure", "레저", ("스포츠", "레저", "골프", "헬스")),
    MerchantCategory("telecom", "통신", ("통신", "모바일", "휴대폰")),
    MerchantCategory("culture", "문화", ("서점", "영화", "공연", "문화")),
    MerchantCategory("shopping", "쇼핑", ("쇼핑", "의류", "잡화", "화장품")),
    MerchantCategory("transit", "교통", ("교통", "철도", "주차")),
)


def normalize_merchant_category(raw_category: str | None, merchant_name: str) -> tuple[str, str]:
    raw_code = (raw_category or "").strip().lower()
    for category in MERCHANT_CATEGORIES:
        if raw_code == category.code:
            return category.code, category.label

    searchable = f"{raw_category or ''} {merchant_name}".lower()
    for category in MERCHANT_CATEGORIES:
        if any(keyword in searchable for keyword in category.keywords):
            return category.code, category.label
    return "local", "지역 가맹점"
