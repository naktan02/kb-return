"""소비 코치가 입력 예산을 넘지 않고 허용된 KB카드만 배분하는지 검증한다."""

from app.domain.types import CoachPlanRequest
from app.services.coach import build_coach_plan


def test_coach_exposes_the_next_performance_gap() -> None:
    plan = build_coach_plan(
        CoachPlanRequest(prompt="커피 10만원, 교통 8만원 어떻게 나눠 써?", budget_krw=180_000)
    )
    assert plan["additional_spend_krw"] == 0
    assert all(item["performance_gap_krw"] > 0 for item in plan["allocations"])
    assert "예정한 소비" in plan["guardrail"]
    assert plan["allocations"][0]["next_tier_spend_krw"] == 300_000
    assert plan["allocations"][0]["projected_tier_spend_krw"] == 300_000
    assert plan["allocations"][0]["remaining_after_plan_krw"] == 0
    assert plan["allocations"][0]["planned_amount_krw"] == 100_000
    assert plan["allocations"][1]["planned_amount_krw"] == 80_000
    assert plan["allocations"][0]["expected_benefit_krw"] == 5_000
    assert "100,000원 결제하면" in plan["allocations"][0]["reason"]
    assert "5,000원 혜택을 받을 수 있어요" in plan["allocations"][0]["reason"]
    assert plan["total_expected_benefit_krw"] == sum(
        item["expected_benefit_krw"] for item in plan["allocations"]
    )


def test_coach_never_allocates_more_than_the_interpreted_budget() -> None:
    plan = build_coach_plan(
        CoachPlanRequest(prompt="여행 80만원 카드 추천해줘", budget_krw=800_000)
    )
    assert sum(item["planned_amount_krw"] for item in plan["allocations"]) == 800_000
    assert plan["allocations"][0]["expected_benefit_krw"] == 20_000
    assert plan["allocations"][0]["benefit_label"] == "항공·숙박 10% 할인"
