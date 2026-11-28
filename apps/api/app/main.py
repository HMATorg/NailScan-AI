from __future__ import annotations

import time
from collections import defaultdict
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1 import admin, auth, knowledge, models, reviewer, screenings, system, workflows
from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger
from app.database.base import AsyncSessionLocal, init_db
from app.database.seed import seed_database
from app.modules.inference.engine import inference_engine

configure_logging()
logger = get_logger("main")

# Simple in-memory sliding-window rate limiter per client IP
_RATE_BUCKETS: dict[str, list[float]] = defaultdict(list)
RATE_LIMIT_REQUESTS = 180
RATE_LIMIT_WINDOW_SEC = 60


@asynccontextmanager
async def lifespan(_app: FastAPI):
    await init_db()
    async with AsyncSessionLocal() as db:
        await seed_database(db)

    try:
        inference_engine.initialize()
    except Exception as exc:
        # Degrade gracefully rather than crashing the entire API process
        logger.error("startup_model_load_failed", error=str(exc))

    yield
    logger.info("nailscan_api_shutdown")


settings = get_settings()
app = FastAPI(
    title="NailScan-AI API",
    version=settings.app_version,
    description="Explainable Intelligent Nail Disease Screening Research Platform API",
    docs_url="/api/v1/docs",
    openapi_url="/api/v1/openapi.json",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-Guest-Token"],
)


@app.middleware("http")
async def security_and_rate_limit_middleware(request: Request, call_next):
    # Rate limiting (skip health endpoints)
    path = request.url.path
    if not path.startswith("/api/v1/health"):
        ip = request.client.host if request.client else "unknown"
        now = time.time()
        bucket = [t for t in _RATE_BUCKETS[ip] if now - t < RATE_LIMIT_WINDOW_SEC]
        if len(bucket) >= RATE_LIMIT_REQUESTS:
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={"detail": "Rate limit exceeded. Please retry shortly."},
            )
        bucket.append(now)
        _RATE_BUCKETS[ip] = bucket

    response: Response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(self), microphone=(), geolocation=()"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; "
        "script-src 'self' 'unsafe-inline'; frame-ancestors 'none';"
    )
    return response


API_PREFIX = "/api/v1"
app.include_router(system.router, prefix=API_PREFIX)
app.include_router(auth.router, prefix=API_PREFIX)
app.include_router(models.router, prefix=API_PREFIX)
app.include_router(screenings.router, prefix=API_PREFIX)
app.include_router(workflows.router, prefix=API_PREFIX)
app.include_router(knowledge.router, prefix=API_PREFIX)
app.include_router(reviewer.router, prefix=API_PREFIX)
app.include_router(admin.router, prefix=API_PREFIX)
