from __future__ import annotations

from collections.abc import Sequence

import httpx

NAVER_STATIC_MAP_URL = "https://maps.apigw.ntruss.com/map-static/v2/raster"


class NaverStaticMapUnavailable(RuntimeError):
    """Raised when NAVER Maps cannot provide a valid map image."""


async def fetch_naver_static_map(
    *,
    client_id: str,
    client_secret: str,
    center_lat: float,
    center_lng: float,
    selected_lat: float | None = None,
    selected_lng: float | None = None,
    client: httpx.AsyncClient | None = None,
) -> bytes:
    if not client_id or not client_secret:
        raise NaverStaticMapUnavailable("NAVER Maps credentials are not configured")

    markers: list[str] = [
        f"type:d|size:mid|color:0xffbc00|pos:{center_lng:.7f} {center_lat:.7f}"
    ]
    if selected_lat is not None and selected_lng is not None:
        markers.append(
            f"type:d|size:small|color:0x262626|pos:{selected_lng:.7f} {selected_lat:.7f}"
        )

    params: Sequence[tuple[str, str | int]] = [
        ("w", 640),
        ("h", 640),
        ("scale", 2),
        ("format", "png"),
        ("center", f"{center_lng:.7f},{center_lat:.7f}"),
        ("level", 15),
        *(("markers", marker) for marker in markers),
    ]
    headers = {
        "x-ncp-apigw-api-key-id": client_id,
        "x-ncp-apigw-api-key": client_secret,
    }

    owns_client = client is None
    active_client = client or httpx.AsyncClient(
        timeout=httpx.Timeout(6.0, connect=2.0),
        follow_redirects=False,
    )
    try:
        response = await active_client.get(
            NAVER_STATIC_MAP_URL,
            params=params,
            headers=headers,
        )
        response.raise_for_status()
    except httpx.HTTPError as exc:
        raise NaverStaticMapUnavailable("NAVER Maps image request failed") from exc
    finally:
        if owns_client:
            await active_client.aclose()

    if response.headers.get("content-type", "").split(";")[0] != "image/png":
        raise NaverStaticMapUnavailable("NAVER Maps returned an invalid image")
    return response.content
