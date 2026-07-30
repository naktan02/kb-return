"""공공데이터와 내부 가맹점의 업종 표현을 화면용 공통 분류로 정규화한다.

제공처마다 다른 코드·한글 업종명을 그대로 UI에 노출하면 필터가 갈라지므로,
좁고 안정적인 내부 코드와 고객에게 보일 한글 이름을 한 번에 반환한다.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class MerchantCategory:
    code: str
    label: str
    keywords: tuple[str, ...]


# 원천별 업종명은 필터·혜택 계산 전에 이 우선순위 분류표를 함께 통과한다.
# 더 구체적인 키워드를 위에 두어 넓은 분류가 먼저 잡지 않게 한다.
MERCHANT_CATEGORIES = (
    MerchantCategory("cafe", "카페", ("카페", "커피", "coffee")),
    MerchantCategory("convenience", "편의점", ("편의점", "cu ", "gs25", "세븐일레븐")),
    MerchantCategory("bakery", "베이커리", ("베이커리", "제과", "제빵", "빵집")),
    MerchantCategory("delivery", "배달", ("배달", "딜리버리")),
    MerchantCategory("food", "음식점", ("음식", "식당", "한식", "중식", "일식", "분식")),
    MerchantCategory("grocery", "마트", ("마트", "슈퍼", "식료")),
    MerchantCategory("pets", "반려동물", ("동물병원", "동물약국", "반려동물", "펫", "애견")),
    MerchantCategory("healthcare", "병원·약국", ("병원", "의원", "약국", "의료")),
    MerchantCategory("beauty", "뷰티", ("미용", "헤어", "네일", "뷰티")),
    MerchantCategory("gas", "주유", ("주유", "충전소", "에너지")),
    MerchantCategory("automotive", "자동차", ("자동차", "정비", "세차", "타이어", "카센터")),
    MerchantCategory("education", "교육", ("학원", "교육", "학교")),
    MerchantCategory("travel", "여행·항공", ("여행사", "항공", "공항", "여행")),
    MerchantCategory("accommodation", "숙박", ("호텔", "숙박", "펜션", "모텔")),
    MerchantCategory("sports", "스포츠·운동", ("스포츠", "골프", "헬스", "수영", "요가")),
    MerchantCategory("leisure", "레저", ("레저", "놀이공원", "테마파크", "오락")),
    MerchantCategory("telecom", "통신", ("통신", "모바일", "휴대폰")),
    MerchantCategory("culture", "문화", ("서점", "영화", "공연", "문화")),
    MerchantCategory(
        "shopping",
        "쇼핑",
        ("쇼핑", "백화점", "아울렛", "의류", "잡화", "화장품", "가전", "전자제품"),
    ),
    MerchantCategory("living", "생활", ("가구", "인테리어", "생활용품", "문구")),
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
