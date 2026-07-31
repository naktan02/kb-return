"""FastAPI 애플리케이션을 조립하는 구성 루트.

라우터, 보안 미들웨어, 관측 지표, 시작·종료 자원을 한곳에서 연결한다. 실제 업무
규칙은 하위 계층에 두어 웹 서버와 워커가 같은 정책 코드를 재사용하게 한다.
"""

from __future__ import annotations

import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import uuid4

import structlog
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from sqlalchemy import text

from app.api.router import router
from app.core.config import get_settings
from app.domain.catalog import get_catalog
from app.domain.comparison_catalog import get_comparison_catalog
from app.domain.product_catalog import get_product_catalog
from app.infrastructure.db import SessionLocal, engine
from app.infrastructure.models import Base
from app.services.coach_ai import (
    coach_ai_model,
    coach_ai_provider,
    is_coach_ai_configured,
)
from app.services.policies import synchronize_catalog
from app.services.synthetic_activity import SCENARIOS

logger = structlog.get_logger()
# 지표의 path는 FastAPI가 받은 실제 경로를 사용한다. 운영 대시보드에서 상태코드와
# 지연을 함께 볼 수 있도록 요청 수와 히스토그램을 같은 라벨 축으로 맞춘다.
REQUESTS = Counter(
    "kbreturn_http_requests_total",
    "HTTP requests",
    ["method", "path", "status"],
)
LATENCY = Histogram(
    "kbreturn_http_request_duration_seconds",
    "HTTP request latency",
    ["method", "path"],
)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """시작 시 저장소·정책 투영을 준비하고 종료 시 연결 풀을 정리한다."""

    settings = get_settings()
    # SQLite는 로컬·테스트 편의를 위한 경로다. 운영 PostgreSQL의 스키마 변경은
    # Alembic이 담당하므로 create_all을 호출하지 않는다.
    if settings.database_url.startswith("sqlite"):
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
    async with SessionLocal() as session:
        await synchronize_catalog(session, get_catalog())
    logger.info(
        "kbreturn_started",
        environment=settings.app_env,
        version=settings.app_version,
        policy_snapshot=get_catalog().snapshot_id,
        card_count=len(get_catalog().cards),
        product_count=len(get_product_catalog().products),
    )
    yield
    await engine.dispose()


app = FastAPI(
    title="KB Re:Turn API",
    version="1.0.0",
    description="결정론적 KB국민카드 혜택 리플레이 및 소비 내비게이션 API",
    lifespan=lifespan,
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
)
settings = get_settings()
app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.allowed_host_list)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.public_app_url, "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=[
        "Authorization",
        "Content-Type",
        "X-Idempotency-Key",
        "X-Signature",
        "X-Timestamp",
    ],
)


@app.middleware("http")
async def request_context(request: Request, call_next):
    """요청 추적 ID, 보안 헤더, 처리시간 지표를 모든 응답에 일관되게 적용한다."""

    request_id = request.headers.get("X-Request-ID") or str(uuid4())
    request.state.request_id = request_id
    started = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        logger.exception("unhandled_request_error", request_id=request_id)
        raise
    elapsed = time.perf_counter() - started
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=(self)"
    REQUESTS.labels(request.method, request.url.path, response.status_code).inc()
    LATENCY.labels(request.method, request.url.path).observe(elapsed)
    return response


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    """Pydantic 오류를 RFC 7807 형태로 바꿔 클라이언트 오류 처리를 통일한다."""

    return JSONResponse(
        status_code=422,
        media_type="application/problem+json",
        content={
            "type": "https://kbreturn-aichallenge-demo.825722.xyz/problems/validation",
            "title": "요청값을 확인해 주세요.",
            "status": 422,
            "detail": "입력값이 API 계약과 일치하지 않습니다.",
            "instance": request.url.path,
            "request_id": getattr(request.state, "request_id", None),
            "errors": exc.errors(),
        },
    )


@app.get("/health/live", include_in_schema=False)
async def live() -> dict:
    """프로세스가 HTTP 요청을 받을 수 있는지만 확인한다."""

    return {
        "status": "ok",
        "service": "kbreturn-api",
        "version": settings.app_version,
    }


@app.get("/health/ready", include_in_schema=False)
async def ready() -> JSONResponse:
    """DB와 핵심 카탈로그가 실제 요청을 처리할 준비가 됐는지 확인한다."""

    try:
        async with SessionLocal() as session:
            await session.execute(text("SELECT 1"))
        return JSONResponse(
            {
                "status": "ready",
                "database": "ok",
                "card_policy_count": len(get_catalog().cards),
                "card_product_count": len(get_product_catalog().products),
                "policy_snapshot": get_catalog().snapshot_id,
                "comparison_card_count": len(get_comparison_catalog().cards),
                "comparison_snapshot": get_comparison_catalog().snapshot_id,
                "map_provider": {
                    "name": "NAVER_MAPS",
                    "configured": bool(settings.naver_maps_client_id),
                },
                "synthetic_activity": {
                    "enabled": settings.synthetic_activity_enabled,
                    "scenario_count": len(SCENARIOS),
                    "interval_seconds": settings.synthetic_activity_interval_seconds,
                    "ai_selector": (
                        "LLM_JSON_SCHEMA"
                        if settings.llm_enabled and settings.llm_base_url and settings.llm_model
                        else "LOCAL_CONTEXT_MODEL"
                    ),
                },
                "coach_ai": {
                    "enabled": is_coach_ai_configured(settings),
                    "fallback_active": not is_coach_ai_configured(settings),
                    "provider": coach_ai_provider(settings),
                    "model": coach_ai_model(settings),
                    "structured_intent": True,
                    "deterministic_benefit_engine": True,
                },
            }
        )
    except Exception as exc:
        return JSONResponse(
            status_code=503,
            content={"status": "not_ready", "database": "failed", "detail": str(exc)},
        )


@app.get("/metrics", include_in_schema=False)
async def metrics() -> PlainTextResponse:
    """Prometheus 수집기가 읽는 표준 텍스트 지표."""

    return PlainTextResponse(generate_latest(), media_type=CONTENT_TYPE_LATEST)


app.include_router(router, prefix="/api/v1")
