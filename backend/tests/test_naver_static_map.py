"""NAVER Static Map 프록시가 비밀키를 보호하고 장애를 안전하게 변환하는지 검증한다."""

from __future__ import annotations

import httpx
import pytest

from app.services.naver_static_map import (
    NaverStaticMapUnavailable,
    fetch_naver_static_map,
)


@pytest.mark.asyncio
async def test_static_map_keeps_credentials_in_headers_and_adds_markers() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["x-ncp-apigw-api-key-id"] == "client-id"
        assert request.headers["x-ncp-apigw-api-key"] == "client-secret"
        assert "client-secret" not in str(request.url)
        assert request.url.params["center"] == "126.9279072,37.5208718"
        assert len(request.url.params.get_list("markers")) == 2
        return httpx.Response(
            200,
            content=b"\x89PNG\r\n\x1a\nmap",
            headers={"content-type": "image/png"},
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        result = await fetch_naver_static_map(
            client_id="client-id",
            client_secret="client-secret",
            center_lat=37.5208718,
            center_lng=126.9279072,
            selected_lat=37.521,
            selected_lng=126.929,
            client=client,
        )

    assert result.startswith(b"\x89PNG")


@pytest.mark.asyncio
async def test_static_map_rejects_non_image_response() -> None:
    async def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            content=b'{"error":"not an image"}',
            headers={"content-type": "application/json"},
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(NaverStaticMapUnavailable):
            await fetch_naver_static_map(
                client_id="client-id",
                client_secret="client-secret",
                center_lat=37.5208718,
                center_lng=126.9279072,
                client=client,
            )
