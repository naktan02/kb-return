"""OpenAI 호환 추론 API의 공급자 차이를 흡수하는 공통 전송 모듈.

업무 서비스는 URL, 인증 헤더, JSON Schema 전달 방식과 응답 포맷을 직접 다루지
않는다. 이 모듈은 구조화된 JSON을 받아오는 일까지만 담당하고, 카드·금액·의도
같은 업무 판단은 호출한 서비스가 검증한다.
"""

from __future__ import annotations

import asyncio
import json
import re
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

import httpx

from app.core.config import Settings

DEFAULT_OPENAI_BASE_URL = "https://api.openai.com/v1"
NVIDIA_NIM_HOST = "integrate.api.nvidia.com"
LLM_CONCURRENCY_LIMIT = 8


class LlmProvider(StrEnum):
    """현재 지원하는 OpenAI 호환 공급자 구분."""

    OPENAI = "OPENAI"
    NVIDIA_NIM = "NVIDIA_NIM"


@dataclass(frozen=True)
class LlmEndpoint:
    """호출 시점에 확정된 공급자·주소·모델."""

    provider: LlmProvider
    base_url: str
    model: str


class LlmClientError(RuntimeError):
    """외부 호출 또는 구조화 응답 해석에 실패했음을 나타내는 경계 오류."""


_request_slots = asyncio.Semaphore(LLM_CONCURRENCY_LIMIT)


def _secret_value(value: Any) -> str:
    """일반 문자열과 Pydantic SecretStr을 같은 방식으로 읽는다."""

    getter = getattr(value, "get_secret_value", None)
    return str(getter() if callable(getter) else value or "")


def is_llm_configured(settings: Settings) -> bool:
    """기능 플래그와 인증키가 모두 있을 때만 외부 추론을 허용한다."""

    return settings.llm_enabled and bool(_secret_value(settings.llm_api_key).strip())


def resolve_llm_endpoint(
    settings: Settings,
    *,
    default_model: str,
    default_base_url: str = DEFAULT_OPENAI_BASE_URL,
) -> LlmEndpoint:
    """환경 설정을 공급자에 맞는 불변 호출 정보로 변환한다."""

    base_url = (settings.llm_base_url or default_base_url).rstrip("/")
    provider = (
        LlmProvider.NVIDIA_NIM
        if NVIDIA_NIM_HOST in base_url.casefold()
        else LlmProvider.OPENAI
    )
    return LlmEndpoint(
        provider=provider,
        base_url=base_url,
        model=settings.llm_model or default_model,
    )


def _headers(settings: Settings) -> dict[str, str]:
    headers = {"Content-Type": "application/json"}
    api_key = _secret_value(settings.llm_api_key).strip()
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    return headers


def _message_content(body: dict[str, Any]) -> str:
    """문자열·텍스트 배열·코드펜스를 하나의 JSON 문자열로 정규화한다."""

    try:
        content = body["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise LlmClientError("LLM response does not contain message content") from exc

    if isinstance(content, list):
        content = "".join(
            part.get("text", "")
            for part in content
            if isinstance(part, dict)
        )
    if not isinstance(content, str):
        raise LlmClientError("LLM content must be a string")

    normalized = content.strip()
    if normalized.startswith("```"):
        normalized = re.sub(r"^```(?:json)?\s*", "", normalized, count=1)
        normalized = re.sub(r"\s*```$", "", normalized, count=1)
    start = normalized.find("{")
    end = normalized.rfind("}")
    if start < 0 or end < start:
        raise LlmClientError("LLM response does not contain a JSON object")
    return normalized[start : end + 1]


def structured_chat_payload(
    endpoint: LlmEndpoint,
    *,
    messages: list[dict[str, str]],
    schema_name: str,
    schema: dict[str, Any],
    max_tokens: int | None = None,
) -> dict[str, Any]:
    """공급자가 지원하는 방식으로 닫힌 JSON Schema 요청을 만든다."""

    normalized_messages = [dict(message) for message in messages]
    payload: dict[str, Any] = {
        "model": endpoint.model,
        "temperature": 0,
        "messages": normalized_messages,
    }
    if max_tokens is not None:
        payload["max_tokens"] = max_tokens

    if endpoint.provider == LlmProvider.OPENAI:
        payload["response_format"] = {
            "type": "json_schema",
            "json_schema": {
                "name": schema_name,
                "strict": True,
                "schema": schema,
            },
        }
    else:
        # NVIDIA NIM의 일부 모델은 response_format을 받지 않는다. 같은 스키마를
        # 시스템 메시지에 넣고 서버에서 다시 Pydantic 검증해 허용 범위를 지킨다.
        normalized_messages[0]["content"] += (
            " The response must validate against this JSON Schema: "
            + json.dumps(schema, separators=(",", ":"))
        )
    return payload


async def request_structured_json(
    settings: Settings,
    endpoint: LlmEndpoint,
    *,
    messages: list[dict[str, str]],
    schema_name: str,
    schema: dict[str, Any],
    max_tokens: int | None = None,
) -> str:
    """구조화 요청을 보내고 검증 가능한 JSON 문자열만 반환한다."""

    payload = structured_chat_payload(
        endpoint,
        messages=messages,
        schema_name=schema_name,
        schema=schema,
        max_tokens=max_tokens,
    )
    try:
        async with (
            _request_slots,
            httpx.AsyncClient(
                timeout=settings.llm_timeout_seconds,
                follow_redirects=False,
            ) as client,
        ):
            response = await client.post(
                f"{endpoint.base_url}/chat/completions",
                json=payload,
                headers=_headers(settings),
            )
            response.raise_for_status()
        return _message_content(response.json())
    except (httpx.HTTPError, TypeError, ValueError) as exc:
        raise LlmClientError("structured LLM request failed") from exc


async def request_moderation(
    settings: Settings,
    endpoint: LlmEndpoint,
    prompt: str,
) -> bool:
    """OpenAI moderation을 지원하는 공급자에서만 명백한 유해 입력을 확인한다."""

    if endpoint.provider != LlmProvider.OPENAI:
        return False
    try:
        async with httpx.AsyncClient(
            timeout=settings.llm_timeout_seconds,
            follow_redirects=False,
        ) as client:
            response = await client.post(
                f"{endpoint.base_url}/moderations",
                json={"model": "omni-moderation-latest", "input": prompt},
                headers=_headers(settings),
            )
            response.raise_for_status()
        return bool(response.json()["results"][0]["flagged"])
    except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError):
        # moderation을 제공하지 않는 OpenAI 호환 게이트웨이에서도 로컬 필터와
        # 구조화 응답 검증은 계속 작동해야 한다.
        return False
