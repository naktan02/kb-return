"""지도 화면에만 별도 가맹점 DB의 읽기 모델을 연결한다.

KB Re:Turn의 결제·정책·혜택 원장과 외부 가맹점 DB는 소유권을 공유하지 않는다.
이 어댑터는 내부 API가 공개한 버전 고정 지도 타일만 읽고, 외부 DB에 직접
접속하거나 쓰지 않는다. 연계가 꺼졌거나 응답하지 않아도 한국조폐공사 스냅샷과
검수 기준 가맹점으로 지도 기능을 계속 제공한다.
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
    """위경도를 외부 지도 원장과 같은 Web Mercator 타일 좌표로 바꾼다."""

    tile_count = 2**zoom
    x = int((lng + 180.0) / 360.0 * tile_count)
    latitude_radians = math.radians(max(-85.05112878, min(85.05112878, lat)))
    y = int(
        (1 - math.asinh(math.tan(latitude_radians)) / math.pi)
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
    """내부 읽기 API를 호출하고 짧은 프로세스 캐시로 연계 부하를 제한한다."""

    base_url = settings.map_merchant_ledger_base_url.rstrip("/")
    cache_key = f"{base_url}{path}"
    now = time.monotonic()
    cached = _tile_cache.get(cache_key)
    if cached is not None and cached[0] > now:
        return cached[1]

    async with httpx.AsyncClient(
        base_url=base_url,
        timeout=settings.map_merchant_ledger_timeout_seconds,
        # 외부 서비스의 공개 읽기 라우트만 사용한다. 실제 내부 호스트명이나
        # 배포 네트워크 이름을 HTTP 계약으로 노출하지 않는다.
        headers={"Host": "localhost", "Accept": "application/json"},
    ) as client:
        response = await client.get(path)
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, dict):
            raise ValueError("map merchant ledger response must be an object")

    async with _cache_lock:
        if len(_tile_cache) >= 128:
            oldest_key = min(_tile_cache, key=lambda key: _tile_cache[key][0])
            _tile_cache.pop(oldest_key, None)
        _tile_cache[cache_key] = (now + cache_seconds, payload)
    return payload


async def _manifest(settings: Settings) -> dict[str, Any]:
    """현재 읽을 수 있는 원장 버전과 타일 축척을 확인한다."""

    source = settings.map_merchant_ledger_source_system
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


def _place_from_feature(
    source: str,
    version: str,
    feature: dict[str, Any],
) -> dict[str, Any] | None:
    """개별 점포 피처를 Re:Turn의 공통 가맹점 모양으로 정규화한다."""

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
        return None

    category = feature.get("std_industry_category") or feature.get("small_category")
    category_name = (
        str(category.get("name") or "") if isinstance(category, dict) else ""
    )
    category_code, category_label = normalize_merchant_category(
        category_name,
        display_name,
    )
    return {
        "id": f"merchant-ledger-{source_place_id}",
        "name": display_name,
        "category": category_label,
        "merchant_category": category_code,
        "lat": float(latitude),
        "lng": float(longitude),
        "source": "MAP_MERCHANT_LEDGER",
        "provenance": [
            {
                "source_system": source,
                "source_place_id": source_place_id,
                "version": version,
                "updated_at": feature.get("updated_at"),
            }
        ],
    }


async def nearby_map_merchant_places(
    settings: Settings,
    *,
    lat: float,
    lng: float,
    radius_m: int,
) -> list[dict[str, Any]]:
    """현재 위치를 덮는 버전 고정 타일에서 지도 후보만 읽는다."""

    if not settings.map_merchant_ledger_enabled:
        return []
    try:
        manifest = await _manifest(settings)
        minimum_zoom = int(manifest.get("min_zoom", 6))
        maximum_zoom = int(manifest.get("max_zoom", 16))
        zoom = max(minimum_zoom, min(maximum_zoom, 16))
        center_x, center_y = _tile_coordinate(lat, lng, zoom)
        source = str(manifest["source_system"])
        version = str(manifest["version"])
        tile_count = 2**zoom
        paths = [
            (
                f"/api/v1/public/merchant-map/tiles/{source}/{version}/"
                f"{zoom}/{(center_x + dx) % tile_count}/"
                f"{max(0, min(tile_count - 1, center_y + dy))}.json"
            )
            for dx in (-1, 0, 1)
            for dy in (-1, 0, 1)
        ]
        responses = await asyncio.gather(
            *[_get_json(settings, path, cache_seconds=300) for path in paths],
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
                place = _place_from_feature(source, version, feature)
                if place is not None:
                    places[place["id"]] = place

            # 원장이 아직 개별 점포 축척을 제공하지 않는 지역은 셀 대표점만
            # 보조 후보로 사용한다. 화면에서는 실제 점포 좌표보다 뒤에 정렬한다.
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
                place_id = (
                    f"merchant-ledger-area-{tile_identity.replace('/', '-')}-{bucket_id}"
                )
                places[place_id] = {
                    "id": place_id,
                    "name": display_name,
                    "category": category_label,
                    "merchant_category": category_code,
                    "lat": float(latitude),
                    "lng": float(longitude),
                    "source": "MAP_MERCHANT_LEDGER",
                    "location_precision": "AREA_CENTER",
                    "provenance": [
                        {
                            "source_system": source,
                            "source_place_id": source_place_id,
                            "version": version,
                            "place_count": bucket.get("place_count"),
                            "mapped_place_count": bucket.get("mapped_place_count"),
                            "requested_radius_m": radius_m,
                        }
                    ],
                }
        return list(places.values())
    except Exception as exc:
        # 장애 로그에는 내부 URL·원장 식별값·가맹점 원문을 남기지 않는다.
        logger.warning(
            "map_merchant_ledger_unavailable",
            error_type=type(exc).__name__,
        )
        return []
