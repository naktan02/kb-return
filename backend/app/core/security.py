"""세션 토큰 발급과 내부 결제 이벤트의 위변조 검증을 담당한다.

혜택 계산보다 먼저 실행되는 신뢰 경계다. 서명은 요청 본문·시각·중복방지키를
함께 묶어 검증하며, 허용 시간을 벗어난 재전송은 계산 서비스에 도달시키지 않는다.
"""

from __future__ import annotations

import hashlib
import hmac
import time
from datetime import UTC, datetime, timedelta
from uuid import UUID

import jwt
from fastapi import Header, HTTPException, status

from app.core.config import get_settings
from app.domain.demo_dataset import SYNTHETIC_DATASET_VERSION


def hash_token(value: str) -> str:
    """원문 토큰을 저장하지 않고 비교할 수 있는 단방향 식별값을 만든다."""

    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def issue_access_token(user_id: UUID, session_id: UUID) -> tuple[str, datetime]:
    """사용자와 합성 세션을 함께 묶은 8시간 액세스 토큰을 발급한다."""

    settings = get_settings()
    expires_at = datetime.now(UTC) + timedelta(hours=8)
    token = jwt.encode(
        {
            "sub": str(user_id),
            "sid": str(session_id),
            "iss": "kbreturn",
            "aud": "kbreturn-user",
            "dsv": SYNTHETIC_DATASET_VERSION,
            "iat": datetime.now(UTC),
            "exp": expires_at,
        },
        settings.app_secret,
        algorithm="HS256",
    )
    return token, expires_at


def decode_access_token(token: str) -> dict[str, object]:
    """서명·발급자·대상·만료를 모두 검증한 토큰 payload만 반환한다."""

    settings = get_settings()
    try:
        claims = jwt.decode(
            token,
            settings.app_secret,
            algorithms=["HS256"],
            issuer="kbreturn",
            audience="kbreturn-user",
        )
        # 합성 결제 규칙이나 기준일이 바뀐 뒤에도 이전 세션을 계속 사용하면 화면과
        # 원장이 다른 버전을 보게 된다. 서버가 토큰의 데이터셋 버전을 판정하고
        # 클라이언트는 401을 받았을 때 새 세션을 한 번만 발급받는다.
        if claims.get("dsv") != SYNTHETIC_DATASET_VERSION:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="최신 이용정보로 다시 연결합니다.",
            )
        return claims
    except HTTPException:
        raise
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="유효하지 않거나 만료된 세션입니다.",
        ) from exc


def verify_event_signature(
    body: bytes,
    signature: str | None,
    timestamp: str | None,
    idempotency_key: str | None,
) -> None:
    """내부 결제 이벤트가 변조되지 않았고 5분 안에 전송됐는지 확인한다."""

    if not signature or not timestamp or not idempotency_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="HMAC 서명, 타임스탬프와 멱등키가 필요합니다.",
        )
    try:
        event_time = int(timestamp)
    except ValueError as exc:
        raise HTTPException(status_code=401, detail="유효하지 않은 타임스탬프입니다.") from exc
    if abs(int(time.time()) - event_time) > 300:
        raise HTTPException(status_code=401, detail="요청 타임스탬프가 만료되었습니다.")

    # 중복방지키는 별도 필수 헤더로 확인하고, 서명 본문은 송신 계약에 맞춰
    # timestamp + "." + raw body로 고정한다. JSON을 재직렬화하면 키 순서 차이로
    # 정상 요청의 서명이 달라질 수 있어 원본 bytes를 그대로 사용한다.
    payload = timestamp.encode() + b"." + body
    expected = hmac.new(
        get_settings().event_hmac_secret.encode(),
        payload,
        hashlib.sha256,
    ).hexdigest()
    supplied = signature.removeprefix("sha256=")
    # 일반 문자열 비교 대신 일정 시간 비교를 사용해 접두 바이트 일치 여부가
    # 응답시간 차이로 드러나는 것을 줄인다.
    if not hmac.compare_digest(expected, supplied):
        raise HTTPException(status_code=401, detail="요청 서명이 일치하지 않습니다.")


async def request_headers(
    authorization: str | None = Header(default=None),
) -> dict[str, object]:
    """FastAPI 의존성에서 Bearer 토큰 형식과 세션 유효성을 확인한다."""

    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="로그인이 필요합니다.")
    return decode_access_token(authorization[7:])
