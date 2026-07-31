"""공통 AI 전송 모듈의 공급자별 요청 계약을 검증한다."""

from app.core.config import Settings
from app.infrastructure.llm_client import (
    LlmProvider,
    resolve_llm_endpoint,
    structured_chat_payload,
)

SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["code"],
    "properties": {"code": {"type": "string"}},
}
MESSAGES = [{"role": "system", "content": "Return JSON."}]


def test_openai_compatible_provider_uses_strict_response_format() -> None:
    endpoint = resolve_llm_endpoint(
        Settings(
            llm_base_url="https://approved-llm.example/v1",
            llm_model="approved-model",
        ),
        default_model="fallback-model",
    )
    payload = structured_chat_payload(
        endpoint,
        messages=MESSAGES,
        schema_name="decision",
        schema=SCHEMA,
        max_tokens=120,
    )

    assert endpoint.provider == LlmProvider.OPENAI
    assert payload["model"] == "approved-model"
    assert payload["max_tokens"] == 120
    assert payload["response_format"]["json_schema"]["strict"] is True


def test_nvidia_provider_moves_schema_to_system_message() -> None:
    endpoint = resolve_llm_endpoint(
        Settings(
            llm_base_url="https://integrate.api.nvidia.com/v1",
            llm_model="openai/gpt-oss-20b",
        ),
        default_model="fallback-model",
    )
    payload = structured_chat_payload(
        endpoint,
        messages=MESSAGES,
        schema_name="decision",
        schema=SCHEMA,
    )

    assert endpoint.provider == LlmProvider.NVIDIA_NIM
    assert "response_format" not in payload
    assert "JSON Schema" in payload["messages"][0]["content"]
    # 호출자가 재사용하는 입력 메시지를 전송 모듈이 변경하면 안 된다.
    assert MESSAGES[0]["content"] == "Return JSON."
