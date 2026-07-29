"""SQLAlchemy 비동기 엔진과 요청 단위 세션 생명주기를 제공한다.

세션을 사용하는 쪽은 업무 트랜잭션의 commit 시점을 명시한다. 의존성 종료 전에
예외가 발생하면 rollback하여 다음 요청에 실패 상태가 전파되지 않게 한다.
"""

from __future__ import annotations

from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings

settings = get_settings()
engine = create_async_engine(
    settings.database_url,
    pool_pre_ping=True,
    echo=False,
)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


async def get_session() -> AsyncIterator[AsyncSession]:
    """요청마다 독립 세션을 열고 응답이 끝나면 연결 풀에 반환한다.

    ``async with`` 종료는 commit되지 않은 트랜잭션을 정리한다. 쓰기 서비스가
    성공 경계를 명확히 드러내도록 자동 commit은 하지 않는다.
    """

    async with SessionLocal() as session:
        yield session
