from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.database.base import get_db
from app.database.models import ModelVersion
from app.modules.inference.engine import inference_engine
from app.modules.research.service import get_classes_with_education, load_evaluation_artifacts

router = APIRouter(prefix="/models", tags=["Models & Research"])


@router.get("/active")
async def get_active_model(db: Annotated[AsyncSession, Depends(get_db)]):
    res = await db.execute(select(ModelVersion).where(ModelVersion.activation_status == "active"))
    mv = res.scalar_one_or_none()
    return {
        "ready": inference_engine.is_ready,
        "version": mv.version if mv else inference_engine.model_version,
        "model_name": mv.model_name if mv else f"NailScan {inference_engine.architecture}",
        "architecture": mv.architecture if mv else inference_engine.architecture,
        "artifact_checksum": mv.artifact_checksum if mv else inference_engine.checkpoint_sha256,
        "device": str(inference_engine.device),
        "num_classes": len(inference_engine.classes),
        "classes": inference_engine.classes,
        "calibration": {
            "temperature": inference_engine.config.get("temperature"),
            "confidence_threshold": inference_engine.config.get("confidence_threshold"),
        },
        "intended_use": inference_engine.config.get("intended_use", "research only; not a diagnosis"),
    }


@router.get("/classes")
async def get_supported_classes():
    classes = inference_engine.classes
    if not classes:
        eval_data = load_evaluation_artifacts()
        classes = eval_data.get("confusion_matrix", {}).get("labels", [])
    return {
        "num_classes": len(classes),
        "classes": get_classes_with_education(classes),
    }


@router.get("/evaluation")
async def get_model_evaluation():
    return load_evaluation_artifacts()


@router.get("/evaluation/artifacts/{filename}")
async def get_evaluation_image(filename: str):
    allowed = {"confusion_matrix.png", "gradcam_gallery.png"}
    if filename not in allowed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Artifact not found.")
    path = get_settings().resolved_artifacts_dir / "evaluation" / filename
    if not path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evaluation image unavailable.")
    return Response(content=path.read_bytes(), media_type="image/png")
