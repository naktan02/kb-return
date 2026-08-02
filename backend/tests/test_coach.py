"""소비 코치가 입력 예산을 넘지 않고 허용된 KB카드만 배분하는지 검증한다."""

from app.domain.types import CoachPlanRequest
from app.services.coach import build_coach_plan, build_coach_refusal


def test_coach_exposes_the_next_performance_gap() -> None:
    plan = build_coach_plan(
        CoachPlanRequest(prompt="커피 10만원, 교통 8만원 어떻게 나눠 써?", budget_krw=180_000),
        owned_card_codes=("KB-NORI2-KBPAY", "KB-KPASS-CREDIT"),
    )
    assert plan["additional_spend_krw"] == 0
    assert all(item["performance_gap_krw"] > 0 for item in plan["allocations"])
    assert plan["guardrail"] == ""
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
        CoachPlanRequest(prompt="여행 80만원 카드 추천해줘", budget_krw=800_000),
        owned_card_codes=("KB-WISH-TRAVEL",),
    )
    assert sum(item["planned_amount_krw"] for item in plan["allocations"]) == 800_000
    assert plan["allocations"][0]["expected_benefit_krw"] == 20_000
    assert plan["allocations"][0]["benefit_label"] == "항공·숙박 10% 할인"


def test_coach_displays_mileage_as_mileage_instead_of_won() -> None:
    plan = build_coach_plan(
        CoachPlanRequest(
            prompt="배달의민족에서 저녁 시키려는데, 5만원 쓰면 어떤 혜택이 있어요?",
            budget_krw=50_000,
        ),
        hint_codes=("DELIVERY",),
        owned_card_codes=("KB-SKYPASS-PLATINUM",),
    )

    allocation = plan["allocations"][0]
    assert allocation["benefit_unit"] == "MILEAGE"
    assert allocation["expected_benefit_value"] == 33
    assert allocation["expected_benefit_display"] == "33마일리지"
    assert "33마일리지를 받을 수 있어요" in allocation["reason"]
    assert plan["total_expected_benefit_display"] == "33마일리지"


def test_ai_hint_changes_only_the_allowed_deterministic_category() -> None:
    plan = build_coach_plan(
        CoachPlanRequest(prompt="아메리카노 5만원 혜택", budget_krw=50_000),
        hint_codes=("CAFE",),
        owned_card_codes=("KB-NORI2-KBPAY",),
        explanation_source="OPENAI_STRUCTURED_INTENT",
        ai_metadata={"model": "gpt-4o-mini"},
    )

    assert plan["in_scope"] is True
    assert plan["allocations"][0]["card_code"] == "KB-NORI2-KBPAY"
    assert plan["allocations"][0]["planned_amount_krw"] == 50_000
    assert plan["explanation_source"] == "OPENAI_STRUCTURED_INTENT"


def test_tax_question_returns_card_policy_checks_instead_of_refusal() -> None:
    plan = build_coach_plan(
        CoachPlanRequest(
            prompt="지방세 30만원 납부할 카드 추천해줘",
            budget_krw=300_000,
        ),
        hint_codes=("TAX",),
        owned_card_codes=("KB-NORI2-KBPAY", "KB-MY-WISH"),
    )

    assert plan["in_scope"] is True
    assert plan["response_mode"] == "POLICY_CHECK"
    assert plan["interpreted_budget_krw"] == 300_000
    assert plan["allocations"] == []
    assert [item["card_code"] for item in plan["policy_checks"]] == [
        "KB-NORI2-KBPAY",
        "KB-MY-WISH",
    ]
    assert all(not item["benefit_eligible"] for item in plan["policy_checks"])
    assert all(not item["performance_eligible"] for item in plan["policy_checks"])
    assert all(item["source_url"] for item in plan["policy_checks"])


def test_refusal_contains_no_card_or_amount_recommendation() -> None:
    refusal = build_coach_refusal(
        explanation_source="LOCAL_SCOPE_CLASSIFIER",
        refusal_code="OUT_OF_SCOPE",
    )

    assert refusal["in_scope"] is False
    assert "결제할 곳과 금액" in refusal["message"]
    assert "allocations" not in refusal


def test_coach_recommends_only_cards_owned_by_the_customer() -> None:
    owned_cards = (
        "KB-NORI2-KBPAY",
        "KB-MY-WISH",
        "KB-KPASS-CHECK",
        "KB-NORI2-PLAY",
    )

    plan = build_coach_plan(
        CoachPlanRequest(
            prompt="쿠팡에서 20만원 쓰려는데, 혜택받을 수 있는 카드가 있어요?",
            budget_krw=200_000,
        ),
        hint_codes=("COUPANG",),
        owned_card_codes=owned_cards,
    )

    assert plan["in_scope"] is True
    assert plan["owned_card_only"] is True
    assert all(item["card_code"] in owned_cards for item in plan["allocations"])
    assert all(item["card_code"] != "KB-COUPANG-WOW" for item in plan["allocations"])


def test_coach_without_amount_returns_policy_benefit_without_invented_price() -> None:
    owned_cards = (
        "KB-NORI2-KBPAY",
        "KB-MY-WISH",
        "KB-KPASS-CHECK",
        "KB-NORI2-PLAY",
    )

    plan = build_coach_plan(
        CoachPlanRequest(prompt="쿠팡에서 혜택받는 카드 추천해줘"),
        hint_codes=("COUPANG",),
        owned_card_codes=owned_cards,
    )

    assert plan["in_scope"] is True
    assert plan["response_mode"] == "BENEFIT_GUIDE"
    assert plan["owned_card_only"] is True
    assert "interpreted_budget_krw" not in plan
    assert "total_expected_benefit_krw" not in plan
    assert "allocations" not in plan
    assert plan["benefit_guides"]
    assert all(item["card_code"] in owned_cards for item in plan["benefit_guides"])
    assert all("expected_benefit_krw" not in item for item in plan["benefit_guides"])
