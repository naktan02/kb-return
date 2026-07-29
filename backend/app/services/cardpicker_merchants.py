"""CardPicker 가맹점 원장의 공개 지도 읽기 모델을 Re:Turn에 연결한다.

CardPicker DB를 직접 공유하거나 쓰지 않고, 원장이 제공하는 버전 고정 지도 타일을
내부 loopback API로 읽는다. 원천 장애·타임아웃은 빈 목록으로 격리해 Re:Turn의
공공데이터와 기준 가맹점 흐름을 계속 유지한다.
"""

from __future__ import annotations

import asyncio
import math
import time
from typing import Any

import httpx
import structlog

from app.core.config import Settings
from app.domain.merchant_taxonomy import normalize_merchant_category

logger = structlog.get_logger()
_manifest_cache: dict[str, tuple[float, dict[str, Any]]] = {}
_tile_cache: dict[str, tuple[float, dict[str, Any]]] = {}
_cache_lock = asyncio.Lock()


def _tile_coordinate(lat: float, lng: float, zoom: int) -> tuple[int, int]:
    """위경도를 Web Mercator 타일 좌표로 바꾼다."""

    tile_count = 2**zoom
    x = int((lng + 180.0) / 360.0 * tile_count)
    latitude_radians = math.radians(max(-85.05112878, min(85.05112878, lat)))
    y = int(
        (
            1
            - math.asinh(math.tan(latitude_radians)) / math.pi
        )
        / 2
        * tile_count
    )
    return x, y


async def _get_json(
    settings: Settings,
    path: str,
    *,
    cache_seconds: int,
) -> dict[str, Any]:
    base_url = settings.cardpicker_api_base_url.rstrip("/")
    cache_key = f"{base_url}{path}"
    now = time.monotonic()
    cached = _tile_cache.get(cache_key)
    if cached is not None and cached[0] > now:
        return cached[1]

    async with httpx.AsyncClient(
        base_url=base_url,
        timeout=settings.cardpicker_merchant_timeout_seconds,
        headers={"Host": "localhost", "Accept": "application/json"},
    ) as client:
        response = await client.get(path)
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, dict):
            raise ValueError("CardPicker map response must be an object")
    async with _cache_lock:
        # 프로세스 캐시는 장애 격리용이며 원장의 버전을 대체하지 않는다.
        if len(_tile_cache) >= 128:
            oldest_key = min(_tile_cache, key=lambda key: _tile_cache[key][0])
            _tile_cache.pop(oldest_key, None)
        _tile_cache[cache_key] = (now + cache_seconds, payload)
    return payload


async def _manifest(settings: Settings) -> dict[str, Any]:
    source = settings.cardpicker_merchant_source_system
    now = time.monotonic()
    cached = _manifest_cache.get(source)
    if cached is not None and cached[0] > now:
        return cached[1]
    payload = await _get_json(
        settings,
        f"/api/v1/public/merchant-map/manifest?source_system={source}",
        cache_seconds=60,
    )
    _manifest_cache[source] = (now + 60, payload)
    return payload


async def nearby_cardpicker_places(
    settings: Settings,
    *,
    lat: float,
    lng: float,
    radius_m: int,
) -> list[dict[str, Any]]:
    """현재 위치를 덮는 버전 고정 타일에서 가맹점 후보를 읽는다."""

    if not settings.cardpicker_merchant_sync_enabled:
        return []
    try:
        manifest = await _manifest(settings)
        minimum_zoom = int(manifest.get("min_zoom", 6))
        maximum_zoom = int(manifest.get("max_zoom", 16))
        # CardPicker 원장은 넓은 축척에서는 상권 밀도만 반환하고, 개별 점포는
        # 16레벨부터 제공한다. 점포 추천 화면에서는 반드시 개별 점포가 나오는
        # 축척을 선택하고 인접 3×3 타일을 함께 읽는다.
        requested_zoom = 16
        zoom = max(minimum_zoom, min(maximum_zoom, requested_zoom))
        center_x, center_y = _tile_coordinate(lat, lng, zoom)
        source = str(manifest["source_system"])
        version = str(manifest["version"])
        tile_count = 2**zoom
        paths = []
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                tile_x = (center_x + dx) % tile_count
                tile_y = max(0, min(tile_count - 1, center_y + dy))
                paths.append(
                    f"/api/v1/public/merchant-map/tiles/{source}/{version}/"
                    f"{zoom}/{tile_x}/{tile_y}.json"
                )
        responses = await asyncio.gather(
            *[
                _get_json(settings, path, cache_seconds=300)
                for path in paths
            ],
            return_exceptions=True,
        )

        places: dict[str, dict[str, Any]] = {}
        for path, response in zip(paths, responses, strict=True):
            if isinstance(response, BaseException):
                continue
            features = response.get("items") or response.get("features") or []
            for feature in features:
                if not isinstance(feature, dict):
                    continue
                latitude = feature.get("latitude")
                longitude = feature.get("longitude")
                display_name = str(feature.get("display_name") or "").strip()
                source_place_id = str(feature.get("source_place_id") or "").strip()
                if (
                    not display_name
                    or not source_place_id
                    or not isinstance(latitude, int | float)
                    or not isinstance(longitude, int | float)
                ):
                    continue
                category = feature.get("std_industry_category") or feature.get(
                    "small_category"
                )
                category_name = (
                    str(category.get("name") or "")
                    if isinstance(category, dict)
                    else ""
                )
                category_code, category_label = normalize_merchant_category(
                    category_name,
                    display_name,
                )
                feature_id = f"{source}:{source_place_id}"
                places[feature_id] = {
                    "id": f"cardpicker-{source_place_id}",
                    "name": display_name,
                    "category": category_label,
                    "merchant_category": category_code,
                    "lat": float(latitude),
                    "lng": float(longitude),
                    "source": "CARDPICKER_MERCHANT_LEDGER",
                    "provenance": [
                        {
                            "source_system": source,
                            "source_place_id": source_place_id,
                            "version": version,
                            "updated_at": feature.get("updated_at"),
                        }
                    ],
                }

            # 운영 원장이 개별 점포 축척보다 낮은 최대 축척을 제공하는 동안에도
            # 연계를 빈 결과로 만들지 않는다. 이때는 셀의 대표 점포와 중심 좌표만
            # 보조 후보로 사용하고, 정밀 점포 타일이 열리면 위 분기가 우선한다.
            if features:
                continue
            tile_identity = "/".join(path.removesuffix(".json").split("/")[-3:])
            for bucket in response.get("buckets") or []:
                if not isinstance(bucket, dict):
                    continue
                display_name = str(bucket.get("representative_name") or "").strip()
                latitude = bucket.get("center_latitude")
                longitude = bucket.get("center_longitude")
                bucket_id = str(bucket.get("id") or "").strip()
                if (
                    not display_name
                    or not bucket_id
                    or not isinstance(latitude, int | float)
                    or not isinstance(longitude, int | float)
                ):
                    continue
                source_place_id = f"area:{tile_identity}:{bucket_id}"
                category_code, category_label = normalize_merchant_category(
                    None,
                    display_name,
                )
                feature_id = f"{source}:{source_place_id}"
                places[feature_id] = {
                    "id": f"cardpicker-area-{tile_identity.replace('/', '-')}-{bucket_id}",
                    "name": display_name,
                    "category": category_label,
                    "merchant_category": category_code,
                    "lat": float(latitude),
                    "lng": float(longitude),
                    "source": "CARDPICKER_MERCHANT_LEDGER",
                    "location_precision": "AREA_CENTER",
                    "provenance": [
                        {
                            "source_system": source,
                            "source_place_id": source_place_id,
                            "version": version,
                            "place_count": bucket.get("place_count"),
                            "mapped_place_count": bucket.get("mapped_place_count"),
                        }
                    ],
                }
        return list(places.values())
    except Exception as exc:
        # URL이나 인증정보는 로그에 넣지 않고 실패 유형만 남긴다.
        logger.warning(
            "cardpicker_merchant_read_unavailable",
            error_type=type(exc).__name__,
        )
        return []
