from __future__ import annotations

import hashlib
import hmac
import time
from datetime import UTC, datetime, timedelta
from uuid import UUID

import jwt
from fastapi import Header, HTTPException, status

from app.core.config import get_settings


def hash_token(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def issue_access_token(user_id: UUID, session_id: UUID) -> tuple[str, datetime]:
    settings = get_settings()
    expires_at = datetime.now(UTC) + timedelta(hours=8)
    token = jwt.encode(
        {
            "sub": str(user_id),
            "sid": str(session_id),
            "iss": "kbreturn",
            "aud": "kbreturn-user",
            "iat": datetime.now(UTC),
            "exp": expires_at,
        },
        settings.app_secret,
        algorithm="HS256",
    )
    return token, expires_at


def decode_access_token(token: str) -> dict[str, object]:
    settings = get_settings()
    try:
        return jwt.decode(
            token,
            settings.app_secret,
            algorithms=["HS256"],
            issuer="kbreturn",
            audience="kbreturn-user",
        )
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

    payload = timestamp.encode() + b"." + body
    expected = hmac.new(
        get_settings().event_hmac_secret.encode(),
        payload,
        hashlib.sha256,
    ).hexdigest()
    supplied = signature.removeprefix("sha256=")
    if not hmac.compare_digest(expected, supplied):
        raise HTTPException(status_code=401, detail="요청 서명이 일치하지 않습니다.")


async def request_headers(
    authorization: str | None = Header(default=None),
) -> dict[str, object]:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="로그인이 필요합니다.")
    return decode_access_token(authorization[7:])
