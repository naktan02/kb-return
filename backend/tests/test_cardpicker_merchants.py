"""CardPicker 점포 원장의 버전 타일을 Re:Turn 업종 체계로 변환하는지 검증한다."""

import pytest

from app.core.config import Settings
from app.services import cardpicker_merchants


@pytest.mark.asyncio
async def test_disabled_cardpicker_reader_never_calls_the_neighbor_service(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def unexpected_manifest(_settings: Settings) -> dict:
        raise AssertionError("disabled integration must not make an HTTP request")

    monkeypatch.setattr(cardpicker_merchants, "_manifest", unexpected_manifest)
    settings = Settings(cardpicker_merchant_sync_enabled=False)

    result = await cardpicker_merchants.nearby_cardpicker_places(
        settings,
        lat=37.5223,
        lng=126.9291,
        radius_m=3_000,
    )

    assert result == []


@pytest.mark.asyncio
async def test_versioned_place_tiles_preserve_merchant_provenance(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def manifest(_settings: Settings) -> dict:
        return {
            "source_system": "SBDC_COMMERCIAL_DISTRICT",
            "version": "2026-07-ledger",
            "min_zoom": 6,
            "max_zoom": 18,
        }

    requested_paths: list[str] = []

    async def tile(
        _settings: Settings,
        path: str,
        *,
        cache_seconds: int,
    ) -> dict:
        requested_paths.append(path)
        assert cache_seconds == 300
        if len(requested_paths) > 1:
            return {"items": []}
        return {
            "items": [
                {
                    "source_place_id": "MA-COFFEE-1",
                    "display_name": "여의도 커피점",
                    "latitude": 37.5223,
                    "longitude": 126.9291,
                    "small_category": {"code": "I21201", "name": "커피 전문점"},
                    "updated_at": "2026-07-29T01:00:00Z",
                }
            ]
        }

    monkeypatch.setattr(cardpicker_merchants, "_manifest", manifest)
    monkeypatch.setattr(cardpicker_merchants, "_get_json", tile)
    settings = Settings(cardpicker_merchant_sync_enabled=True)

    result = await cardpicker_merchants.nearby_cardpicker_places(
        settings,
        lat=37.5223,
        lng=126.9291,
        radius_m=3_000,
    )

    assert len(requested_paths) == 9
    assert all("/16/" in path for path in requested_paths)
    assert result[0]["merchant_category"] == "cafe"
    assert result[0]["source"] == "CARDPICKER_MERCHANT_LEDGER"
    assert result[0]["provenance"][0]["version"] == "2026-07-ledger"


@pytest.mark.asyncio
async def test_area_buckets_keep_the_integration_useful_below_place_zoom(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """운영 최대 축척이 낮아도 대표 점포를 보조 후보로 읽을 수 있어야 한다."""

    async def manifest(_settings: Settings) -> dict:
        return {
            "source_system": "SBDC_COMMERCIAL_DISTRICT",
            "version": "2025-12-ledger",
            "min_zoom": 6,
            "max_zoom": 15,
        }

    async def tile(
        _settings: Settings,
        path: str,
        *,
        cache_seconds: int,
    ) -> dict:
        assert "/15/" in path
        assert cache_seconds == 300
        if not path.endswith("/27937/12694.json"):
            return {"mode": "bucket", "buckets": []}
        return {
            "mode": "bucket",
            "min_zoom_for_places": 16,
            "buckets": [
                {
                    "id": "3:4",
                    "center_latitude": 37.52078,
                    "center_longitude": 126.92691,
                    "representative_name": "여의도 커피점",
                    "place_count": 427,
                    "mapped_place_count": 134,
                }
            ],
        }

    monkeypatch.setattr(cardpicker_merchants, "_manifest", manifest)
    monkeypatch.setattr(cardpicker_merchants, "_get_json", tile)
    settings = Settings(cardpicker_merchant_sync_enabled=True)

    result = await cardpicker_merchants.nearby_cardpicker_places(
        settings,
        lat=37.5208718,
        lng=126.9279072,
        radius_m=3_000,
    )

    assert len(result) == 1
    assert result[0]["name"] == "여의도 커피점"
    assert result[0]["merchant_category"] == "cafe"
    assert result[0]["location_precision"] == "AREA_CENTER"
    assert result[0]["provenance"][0]["place_count"] == 427
