"""공식 출처가 있는 비교 그룹만 예상 위치를 만들고 추정 표시를 남기는지 검증한다."""

from app.domain.cohorts import build_benefit_cohorts


def test_cohort_benefit_positions_cover_age_gender_and_all_customers() -> None:
    cohorts = build_benefit_cohorts("20대", "여성", 68)
    assert [item["code"] for item in cohorts] == [
        "SAME_AGE",
        "SAME_GENDER",
        "ALL_CUSTOMERS",
    ]
    assert all(item["available"] for item in cohorts)
    assert all(item["source_observation_count"] == 10_825 for item in cohorts)
    assert all(1 <= item["percentile"] <= 99 for item in cohorts)
    assert all(item["estimated"] is True for item in cohorts)
    assert all(
        item["method"] == "OFFICIAL_AGGREGATE_POLICY_CALIBRATION"
        for item in cohorts
    )


def test_better_capture_rate_always_improves_estimated_position() -> None:
    lower = build_benefit_cohorts("40대", "남성", 45)
    higher = build_benefit_cohorts("40대", "남성", 75)
    assert all(
        higher_item["percentile"] < lower_item["percentile"]
        for lower_item, higher_item in zip(lower, higher, strict=True)
    )


def test_unknown_public_benchmark_is_not_invented() -> None:
    cohorts = build_benefit_cohorts("기타", "비공개", 68)
    assert cohorts[0]["available"] is False
    assert cohorts[0]["percentile"] is None
    assert cohorts[1]["available"] is False
    assert cohorts[2]["available"] is True
