"""허용된 합성 소비 활동 중 하나를 고르는 제한된 AI 의사결정 경계.

LLM은 서버가 제공한 활동의 인덱스만 선택할 수 있다. 카드·금액·가맹점을 생성하지
못하며, JSON Schema 오류나 시간초과가 나면 동일 입력에 재현 가능한 로컬 점수
모델로 즉시 전환한다.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from typing import Any

import httpx
from pydantic import BaseModel, Field

from app.core.config import Settings

BOT_PROMPT_VERSION = "synthetic-activity-selector.2026-07-29.1"
BOT_SCHEMA_VERSION = "activity-choice.1"
LOCAL_MODEL_VERSION = "kbreturn-contextual-ranker.2026-07-29.1"

CATEGORY_TAGS = {
    "cafe": {"카페", "외식"},
    "online_shopping": {"온라인쇼핑", "쇼핑", "디지털"},
    "transit": {"교통", "출퇴근"},
    "convenience": {"편의점", "생활"},
    "delivery": {"배달", "외식"},
    "subscription": {"구독", "디지털"},
    "grocery": {"마트", "생활"},
    "gas": {"주유", "차량"},
    "education": {"교육"},
    "food": {"외식"},
    "telecom": {"통신", "디지털"},
    "accommodation": {"해외여행", "여행"},
    "app_store": {"구독", "디지털"},
    "overseas": {"해외여행", "여행"},
    "travel": {"해외여행", "여행"},
    "healthcare": {"건강"},
    "local": {"동네상권", "생활"},
}

CATEGORY_ACTIVE_HOURS = {
    "cafe": {7, 8, 9, 10, 14, 15, 16},
    "transit": {7, 8, 9, 17, 18, 19},
    "food": {11, 12, 13, 18, 19, 20},
    "delivery": {11, 12, 18, 19, 20, 21},
    "grocery": {17, 18, 19, 20},
    "convenience": {7, 8, 12, 18, 21, 22},
    "subscription": {20, 21, 22},
    "online_shopping": {12, 13, 20, 21, 22},
}


class ActivityChoice(BaseModel):
    """LLM이 반환할 수 있는 최소 출력 계약."""

    activity_index: int = Field(ge=0)
    confidence: float = Field(ge=0, le=1)
    rationale_code: str = Field(min_length=2, max_length=40, pattern=r"^[A-Z0-9_]+$")


@dataclass(frozen=True)
class ActivityDecision:
    """선택 결과와 재현·감사를 위한 모델/프롬프트 버전."""

    activity_index: int
    confidence: float
    rationale_code: str
    source: str
    model: str
    prompt_version: str = BOT_PROMPT_VERSION
    schema_version: str = BOT_SCHEMA_VERSION


def local_contextual_activity_decision(
    *,
    persona: dict[str, Any],
    activities: list[dict[str, Any]],
    sequence: int,
    hour_kst: int,
) -> ActivityDecision:
    """취향·시간대·순환 탐색을 조합한 항상 사용 가능한 로컬 선택기."""

    if not activities:
        raise ValueError("at least one approved activity is required")
    preferences = {str(value) for value in persona.get("preferences", [])}
    scores: list[tuple[int, float, bool, bool]] = []
    # 순번 기반 탐색 후보를 매번 하나 넣어 취향이 강한 시나리오도 같은 가맹점만
    # 반복하지 않게 한다. 마지막 미세 점수는 동률 순서를 안정화한다.
    exploration_index = sequence % len(activities)
    for index, activity in enumerate(activities):
        category = str(activity.get("category", ""))
        preference_match = bool(preferences & CATEGORY_TAGS.get(category, set()))
        time_match = hour_kst in CATEGORY_ACTIVE_HOURS.get(category, set())
        score = 0.25
        score += 1.15 if preference_match else 0
        score += 0.7 if time_match else 0
        score += 0.62 if index == exploration_index else 0
        score += (len(activities) - index) * 0.0001
        scores.append((index, score, preference_match, time_match))
    chosen_index, chosen_score, preference_match, time_match = max(scores, key=lambda item: item[1])
    denominator = sum(math.exp(item[1]) for item in scores)
    confidence = math.exp(chosen_score) / denominator
    if preference_match and time_match:
        rationale_code = "PREFERENCE_AND_TIME_MATCH"
    elif preference_match:
        rationale_code = "PREFERENCE_MATCH"
    elif time_match:
        rationale_code = "TIME_AFFINITY"
    else:
        rationale_code = "CONTROLLED_EXPLORATION"
    return ActivityDecision(
        activity_index=chosen_index,
        confidence=round(confidence, 6),
        rationale_code=rationale_code,
        source="LOCAL_CONTEXT_MODEL",
        model=LOCAL_MODEL_VERSION,
    )


async def choose_synthetic_activity(
    settings: Settings,
    *,
    persona: dict[str, Any],
    activities: list[dict[str, Any]],
    sequence: int,
    hour_kst: int,
) -> ActivityDecision:
    """승인된 LLM을 우선 사용하되 어떤 오류에서도 로컬 결정으로 끝낸다."""

    fallback = local_contextual_activity_decision(
        persona=persona,
        activities=activities,
        sequence=sequence,
        hour_kst=hour_kst,
    )
    if not (settings.llm_enabled and settings.llm_base_url and settings.llm_model and activities):
        return fallback

    # maximum을 후보 마지막 인덱스로 고정한다. Pydantic 검증과 배열 범위 확인도
    # 다시 수행해 게이트웨이가 strict 옵션을 무시해도 허용 목록 밖으로 나갈 수 없다.
    schema = {
        "type": "object",
        "additionalProperties": False,
        "required": ["activity_index", "confidence", "rationale_code"],
        "properties": {
            "activity_index": {
                "type": "integer",
                "minimum": 0,
                "maximum": len(activities) - 1,
            },
            "confidence": {"type": "number", "minimum": 0, "maximum": 1},
            "rationale_code": {
                "type": "string",
                "pattern": "^[A-Z0-9_]{2,40}$",
            },
        },
    }
    payload = {
        "model": settings.llm_model,
        "temperature": 0,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You select one synthetic consumer activity. "
                    "Never create an amount, card, merchant, or activity. "
                    "Return only the supplied JSON schema."
                ),
            },
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "prompt_version": BOT_PROMPT_VERSION,
                        "synthetic_persona": persona,
                        "hour_kst": hour_kst,
                        "sequence": sequence,
                        "allowed_activities": activities,
                    },
                    ensure_ascii=False,
                    separators=(",", ":"),
                ),
            },
        ],
        "response_format": {
            "type": "json_schema",
            "json_schema": {
                "name": "synthetic_activity_choice",
                "strict": True,
                "schema": schema,
            },
        },
    }
    headers = {"Content-Type": "application/json"}
    if settings.llm_api_key:
        headers["Authorization"] = f"Bearer {settings.llm_api_key}"
    endpoint = f"{settings.llm_base_url.rstrip('/')}/chat/completions"
    try:
        async with httpx.AsyncClient(
            timeout=settings.llm_timeout_seconds,
            follow_redirects=False,
        ) as client:
            response = await client.post(endpoint, json=payload, headers=headers)
            response.raise_for_status()
        body = response.json()
        content = body["choices"][0]["message"]["content"]
        if isinstance(content, list):
            content = "".join(part.get("text", "") for part in content if isinstance(part, dict))
        choice = ActivityChoice.model_validate_json(content)
        if choice.activity_index >= len(activities):
            return fallback
        return ActivityDecision(
            activity_index=choice.activity_index,
            confidence=choice.confidence,
            rationale_code=choice.rationale_code,
            source="LLM_JSON_SCHEMA",
            model=settings.llm_model,
        )
    # 네트워크·응답 구조·스키마 오류는 정상적인 폴백 조건이다. 결제 활동 워커를
    # 중단시키지 않고, 호출자가 source 필드로 어떤 모델이 선택했는지 확인하게 한다.
    except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError):
        return fallback
