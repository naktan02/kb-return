"""공식 상품 탐색 범위와 검수된 계산 정책의 경계를 검증한다."""

from app.domain.product_catalog import get_product_catalog


def test_official_product_profiles_expand_discovery_without_fabricated_rules() -> None:
    catalog = get_product_catalog()

    assert len(catalog.products) >= 100
    assert len(catalog.by_code) == len(catalog.products)
    assert catalog.calculation_ready_count == 30

    profile_only = next(
        product for product in catalog.products if not product.calculation_ready
    )
    assert profile_only.annual_fee_krw is None
    assert profile_only.policy_version is None
    assert profile_only.recommendation_eligible is False
    assert profile_only.image_url


def test_calculation_ready_products_keep_audited_policy_identity() -> None:
    catalog = get_product_catalog()
    ready_products = [
        product for product in catalog.products if product.calculation_ready
    ]

    assert all(product.policy_version for product in ready_products)
    assert all(product.source_sha256 for product in ready_products)
    assert all(product.annual_fee_krw is not None for product in ready_products)
