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
from app.infrastructure.db import SessionLocal, engine
from app.infrastructure.models import Base
from app.services.policies import synchronize_catalog
from app.services.synthetic_activity import SCENARIOS

logger = structlog.get_logger()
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
    settings = get_settings()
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
    return {
        "status": "ok",
        "service": "kbreturn-api",
        "version": settings.app_version,
    }


@app.get("/health/ready", include_in_schema=False)
async def ready() -> JSONResponse:
    try:
        async with SessionLocal() as session:
            await session.execute(text("SELECT 1"))
        return JSONResponse(
            {
                "status": "ready",
                "database": "ok",
                "card_policy_count": len(get_catalog().cards),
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
            }
        )
    except Exception as exc:
        return JSONResponse(
            status_code=503,
            content={"status": "not_ready", "database": "failed", "detail": str(exc)},
        )


@app.get("/metrics", include_in_schema=False)
async def metrics() -> PlainTextResponse:
    return PlainTextResponse(generate_latest(), media_type=CONTENT_TYPE_LATEST)


app.include_router(router, prefix="/api/v1")
