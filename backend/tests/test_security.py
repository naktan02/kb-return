"""세션 토큰의 서명·만료뿐 아니라 합성 데이터셋 경계도 검증한다."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt
import pytest
from fastapi import HTTPException

from app.core.config import get_settings
from app.core.security import decode_access_token, issue_access_token
from app.domain.demo_dataset import SYNTHETIC_DATASET_VERSION


def test_access_token_contains_current_dataset_version() -> None:
    user_id = uuid4()
    token, _expires_at = issue_access_token(user_id, uuid4())

    claims = decode_access_token(token)

    assert claims["sub"] == str(user_id)
    assert claims["dsv"] == SYNTHETIC_DATASET_VERSION


def test_access_token_from_previous_dataset_is_rejected() -> None:
    now = datetime.now(UTC)
    settings = get_settings()
    legacy_token = jwt.encode(
        {
            "sub": str(uuid4()),
            "sid": str(uuid4()),
            "iss": "kbreturn",
            "aud": "kbreturn-user",
            "dsv": "previous-dataset",
            "iat": now,
            "exp": now + timedelta(hours=1),
        },
        settings.app_secret,
        algorithm="HS256",
    )

    with pytest.raises(HTTPException) as captured:
        decode_access_token(legacy_token)

    assert captured.value.status_code == 401
    assert captured.value.detail == "최신 이용정보로 다시 연결합니다."
