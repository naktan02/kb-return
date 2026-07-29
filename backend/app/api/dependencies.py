"""HTTP 요청에서 인증된 고객 식별자를 꺼내는 공통 의존성.

라우터가 토큰 저장 방식이나 JWT 필드명을 직접 알지 않도록 인증 해석을 이
경계에 모은다. 반환된 UUID는 이후 모든 사용자 조회의 소유권 조건으로 쓰인다.
"""

from __future__ import annotations

from uuid import UUID

from fastapi import Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import request_headers
from app.infrastructure.db import get_session


async def current_user_id(
    claims: dict = Depends(request_headers),
    session: AsyncSession = Depends(get_session),
) -> UUID:
    user_id = UUID(str(claims["sub"]))
    if session.bind is not None and session.bind.dialect.name == "postgresql":
        await session.execute(
            text("SELECT set_config('app.current_user_id', :user_id, true)"),
            {"user_id": str(user_id)},
        )
    return user_id
