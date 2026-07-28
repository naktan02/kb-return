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
