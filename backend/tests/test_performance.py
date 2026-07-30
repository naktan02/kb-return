"""전월실적 다구간 정규화와 내비게이터 시연 상태를 검증한다."""

from app.domain.catalog import get_catalog
from app.domain.performance import build_performance_tiers, resolve_performance_state
from app.services.portfolio import build_navigator_state
from app.services.synthetic_activity import SCENARIOS


def test_goodday_exposes_cumulative_300k_and_600k_tiers() -> None:
    card = get_catalog().by_code["KB-GOODDAY"]

    tiers = build_performance_tiers(card)

    assert [tier.threshold_krw for tier in tiers] == [300_000, 600_000]
    assert "주유·통신·교통 10% 할인" in tiers[0].benefit_labels
    assert "마트·음식·카페 10% 할인" not in tiers[0].benefit_labels
    assert "마트·음식·카페 10% 할인" in tiers[1].benefit_labels
    assert tiers[1].unlocked_benefit_labels == ("마트·음식·카페 10% 할인",)


def test_spend_between_tiers_points_to_the_next_boundary() -> None:
    card = get_catalog().by_code["KB-GOODDAY"]

    state = resolve_performance_state(card, 455_000)

    assert state.current_tier_spend_krw == 300_000
    assert state.next_tier_spend_krw == 600_000
    assert state.remaining_to_next_tier_krw == 145_000
    assert state.progress_to_next_tier_percent == 51
    assert state.base_tier_met is True
    assert state.all_tiers_met is False
    assert state.next_tier_benefit_labels == ("마트·음식·카페 10% 할인",)


def test_card_without_performance_requirement_is_always_ready() -> None:
    card = get_catalog().by_code["KB-WISH-TOGETHER"]

    state = resolve_performance_state(card, 0)

    assert build_performance_tiers(card) == ()
    assert state.next_tier_spend_krw is None
    assert state.base_tier_met is True
    assert state.all_tiers_met is True
    assert state.progress_to_next_tier_percent == 100


def test_family_demo_keeps_goodday_between_two_tiers() -> None:
    persona = SCENARIOS["family_manager"].persona()

    state = build_navigator_state(persona, get_catalog())
    goodday = next(card for card in state["cards"] if card["card_code"] == "KB-GOODDAY")

    assert [tier["threshold_krw"] for tier in goodday["performance_tiers"]] == [
        300_000,
        600_000,
    ]
    assert goodday["current_benefit_tier_spend_krw"] == 300_000
    assert goodday["projected_tier_spend_krw"] == 300_000
    assert goodday["next_tier_spend_krw"] == 600_000
    assert goodday["remaining_to_tier_krw"] == 145_000


def test_next_action_uses_a_short_direct_usage_message() -> None:
    persona = SCENARIOS["young_professional"].persona()

    guidance = build_navigator_state(persona, get_catalog())["guidance"]

    assert guidance["kind"] == "COMPLETE_PERFORMANCE"
    assert guidance["title"] == "노리2 체크카드(Play)로 15,000원 더 이용해 보세요."
    assert guidance["card_name"] == "노리2 체크카드(Play)"
    assert guidance["card_image_url"]
    assert "볼까요" not in guidance["title"]
