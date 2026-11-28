from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.database.base import get_db
from app.modules.inference.engine import inference_engine

router = APIRouter(tags=["System"])


@router.get("/health/live")
async def health_live():
    return {"status": "alive", "service": "nailscan-api"}


@router.get("/health/ready")
async def health_ready(response: Response, db: Annotated[AsyncSession, Depends(get_db)]):
    db_ok = False
    try:
        await db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False

    model_ok = inference_engine.is_ready
    ready = db_ok and model_ok
    if not ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return {
        "status": "ready" if ready else "degraded",
        "database": "ok" if db_ok else "error",
        "model_runtime": {
            "ready": model_ok,
            "architecture": inference_engine.architecture or None,
            "version": inference_engine.model_version or None,
            "device": str(inference_engine.device),
            "error": inference_engine.load_error,
        },
    }


@router.get("/version")
async def get_version():
    s = get_settings()
    return {
        "app_name": s.app_name,
        "version": s.app_version,
        "environment": s.app_env,
        "active_model": inference_engine.model_version or None,
        "architecture": inference_engine.architecture or None,
    }
