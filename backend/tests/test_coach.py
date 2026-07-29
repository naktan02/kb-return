"""소비 코치가 입력 예산을 넘지 않고 허용된 KB카드만 배분하는지 검증한다."""

from app.domain.types import CoachPlanRequest
from app.services.coach import build_coach_plan


def test_coach_exposes_the_next_performance_gap() -> None:
    plan = build_coach_plan(
        CoachPlanRequest(prompt="커피 10만원, 교통 8만원 어떻게 나눠 써?", budget_krw=180_000)
    )
    assert plan["additional_spend_krw"] > 0
    assert all(item["performance_gap_krw"] > 0 for item in plan["allocations"])
    assert "이번 달 카드 실적" in plan["guardrail"]
    assert "다음 달에도 혜택" in plan["allocations"][0]["reason"]


def test_coach_never_allocates_more_than_the_interpreted_budget() -> None:
    plan = build_coach_plan(
        CoachPlanRequest(prompt="여행 80만원 카드 추천해줘", budget_krw=800_000)
    )
    assert sum(item["planned_amount_krw"] for item in plan["allocations"]) == 800_000
