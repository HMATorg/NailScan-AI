from __future__ import annotations

import asyncio
import io
import json
import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any

from fastapi import (
    APIRouter,
    Depends,
    File,
    Header,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
    status,
)
from fastapi.responses import StreamingResponse
from PIL import Image
from pydantic import BaseModel, Field
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.logging import get_logger
from app.core.security import hash_token
from app.database.base import AsyncSessionLocal, get_db
from app.database.models import (
    ConsentRecord,
    ExplainabilityResult,
    ModelVersion,
    ProcessingJob,
    QualityAssessment,
    Report,
    ReviewerAssignment,
    Screening,
    ScreeningEvent,
    ScreeningImage,
    ScreeningPrediction,
    User,
)
from app.modules.audit.service import record_audit
from app.modules.auth.dependencies import (
    get_current_user_optional,
    get_guest_token_hash,
    get_user_roles,
)
from app.modules.explainability.gradcam import gradcam_engine
from app.modules.inference.engine import ABSTENTION_MESSAGE, inference_engine
from app.modules.quality.service import quality_engine
from app.modules.reports.generator import REPORT_VERSION, generate_screening_pdf
from app.modules.research.service import CLASS_EDUCATION
from app.modules.storage.service import storage_service, strip_exif_and_encode

logger = get_logger("screenings")
router = APIRouter(prefix="/screenings", tags=["Screenings"])

# In-memory event pub/sub per screening for instant SSE delivery (DB is source of truth)
_EVENT_QUEUES: dict[str, list[asyncio.Queue]] = {}
_CANCEL_FLAGS: set[str] = set()


class CreateScreeningRequest(BaseModel):
    consent_granted: bool = True
    consent_version: str = "1.0"
    body_site: str | None = Field(default=None, max_length=64)
    user_notes: str | None = Field(default=None, max_length=1000)
    save_to_history: bool = True


class ShareScreeningRequest(BaseModel):
    shared_for_review: bool


class AnalyzeRequest(BaseModel):
    generate_gradcam: bool = True
    sync: bool = False


async def _emit_event(
    db: AsyncSession,
    screening_id: str,
    stage: str,
    message: str,
    details: dict[str, Any] | None = None,
) -> dict[str, Any]:
    evt = ScreeningEvent(
        screening_id=screening_id,
        stage=stage,
        message=message,
        details=details,
    )
    db.add(evt)
    await db.flush()
    payload = {
        "id": evt.id,
        "screening_id": screening_id,
        "stage": stage,
        "message": message,
        "details": details,
        "created_at": evt.created_at.isoformat() if evt.created_at else datetime.now(UTC).isoformat(),
    }
    for q in list(_EVENT_QUEUES.get(screening_id, [])):
        try:
            q.put_nowait(payload)
        except asyncio.QueueFull:
            pass
    return payload


async def _get_authorized_screening(
    db: AsyncSession,
    screening_id: str,
    user: User | None,
    guest_hash: str | None,
    allow_reviewer: bool = True,
) -> Screening:
    stmt = (
        select(Screening)
        .options(
            selectinload(Screening.predictions),
            selectinload(Screening.images),
            selectinload(Screening.quality_assessment),
            selectinload(Screening.explanation),
            selectinload(Screening.reports),
            selectinload(Screening.events),
            selectinload(Screening.model_version),
        )
        .where(Screening.id == screening_id, Screening.deleted_at.is_(None))
    )
    res = await db.execute(stmt)
    screening = res.scalar_one_or_none()
    if screening is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Screening not found.")

    # Check ownership
    if user is not None and screening.owner_id == user.id:
        return screening
    if guest_hash is not None and screening.guest_session_hash == guest_hash:
        return screening

    # Authorized clinical reviewer access ONLY if explicitly shared or assigned
    if allow_reviewer and user is not None:
        roles = set(get_user_roles(user))
        if "reviewer" in roles:
            if screening.shared_for_review:
                return screening
            assign_res = await db.execute(
                select(ReviewerAssignment).where(
                    ReviewerAssignment.screening_id == screening.id,
                    ReviewerAssignment.reviewer_id == user.id,
                )
            )
            if assign_res.scalar_one_or_none() is not None:
                return screening

    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to access this screening.")


def _serialize_screening(s: Screening) -> dict[str, Any]:
    pred_edu = CLASS_EDUCATION.get(s.predicted_class or "") if s.predicted_class else None
    orig_img = next((img for img in s.images if img.image_type == "original"), None)
    return {
        "id": s.id,
        "owner_id": s.owner_id,
        "status": s.status,
        "outcome": s.outcome,
        "predicted_class": s.predicted_class,
        "predicted_display_name": (
            pred_edu["display_name"]
            if pred_edu
            else (s.predicted_class.replace("_", " ").title() if s.predicted_class else None)
        ),
        "calibrated_confidence": s.calibrated_confidence,
        "confidence_threshold": (
            s.model_version.configuration.get("confidence_threshold")
            if s.model_version and s.model_version.configuration
            else None
        ),
        "abstention_message": ABSTENTION_MESSAGE if s.outcome == "UNCERTAIN_PREDICTION" else None,
        "image_quality_status": s.image_quality_status,
        "inference_duration_ms": s.inference_duration_ms,
        "body_site": s.body_site,
        "user_notes": s.user_notes,
        "is_ephemeral": s.is_ephemeral,
        "shared_for_review": s.shared_for_review,
        "error_message": s.error_message,
        "model": {
            "version": s.model_version.version if s.model_version else inference_engine.model_version,
            "architecture": s.model_version.architecture if s.model_version else inference_engine.architecture,
        },
        "has_image": orig_img is not None,
        "image_url": f"/api/v1/screenings/{s.id}/media/original" if orig_img else None,
        "predictions": [
            {
                "class_index": p.class_index,
                "class_label": p.class_label,
                "display_name": CLASS_EDUCATION.get(p.class_label, {}).get(
                    "display_name", p.class_label.replace("_", " ").title()
                ),
                "probability": p.probability,
                "ranking": p.ranking,
            }
            for p in sorted(s.predictions, key=lambda x: x.ranking)
        ],
        "education": pred_edu,
        "quality": (
            {
                "engine_version": s.quality_assessment.engine_version,
                "status": s.quality_assessment.assessment_status,
                "details": s.quality_assessment.assessment_details,
            }
            if s.quality_assessment
            else None
        ),
        "explanation": (
            {
                "method": s.explanation.method,
                "target_class": s.explanation.target_class,
                "target_layer": s.explanation.target_layer,
                "status": s.explanation.status,
                "duration_ms": s.explanation.duration_ms,
                "error_message": s.explanation.error_message,
                "heatmap_url": (
                    f"/api/v1/screenings/{s.id}/media/heatmap"
                    if s.explanation.heatmap_storage_key
                    else None
                ),
                "overlay_url": (
                    f"/api/v1/screenings/{s.id}/media/overlay"
                    if s.explanation.overlay_storage_key
                    else None
                ),
                "disclaimer": (
                    "Grad-CAM highlights image regions influencing the model prediction and does not "
                    "establish medically confirmed disease localization."
                ),
            }
            if s.explanation
            else None
        ),
        "has_report": len(s.reports) > 0,
        "events": [
            {
                "id": e.id,
                "stage": e.stage,
                "message": e.message,
                "details": e.details,
                "created_at": e.created_at.isoformat() if e.created_at else None,
            }
            for e in s.events
        ],
        "created_at": s.created_at.isoformat() if s.created_at else None,
        "completed_at": s.completed_at.isoformat() if s.completed_at else None,
    }


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_screening(
    payload: CreateScreeningRequest,
    request: Request,
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User | None, Depends(get_current_user_optional)] = None,
    guest_hash: Annotated[str | None, Depends(get_guest_token_hash)] = None,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
):
    settings = get_settings()
    if user is None and not settings.enable_guest_screening:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Guest screening is disabled. Please sign in to perform a screening.",
        )

    if not payload.consent_granted:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Informed research screening consent is required before submitting an image.",
        )

    # Idempotency check to prevent duplicates on refresh/resubmit
    if idempotency_key:
        q = select(Screening).where(
            Screening.idempotency_key == idempotency_key,
            Screening.deleted_at.is_(None),
        )
        if user:
            q = q.where(Screening.owner_id == user.id)
        elif guest_hash:
            q = q.where(Screening.guest_session_hash == guest_hash)
        existing = (await db.execute(q)).scalar_one_or_none()
        if existing:
            full = await _get_authorized_screening(db, existing.id, user, guest_hash)
            return _serialize_screening(full)

    # Issue a guest session cookie if unauthenticated and none present
    issued_guest_token: str | None = None
    if user is None and guest_hash is None:
        issued_guest_token = secrets.token_urlsafe(24)
        guest_hash = hash_token(issued_guest_token)
        response.set_cookie(
            key="ns_guest_token",
            value=issued_guest_token,
            httponly=True,
            secure=settings.cookie_secure,
            samesite="lax",
            max_age=settings.guest_retention_hours * 3600,
            path="/",
        )

    consent = ConsentRecord(
        user_id=user.id if user else None,
        guest_token_hash=guest_hash if user is None else None,
        consent_type="research_screening_submission",
        consent_version=payload.consent_version,
        granted=True,
    )
    db.add(consent)
    await db.flush()

    mv_res = await db.execute(select(ModelVersion).where(ModelVersion.activation_status == "active"))
    active_mv = mv_res.scalar_one_or_none()

    screening = Screening(
        owner_id=user.id if user else None,
        guest_session_hash=guest_hash if user is None else None,
        model_version_id=active_mv.id if active_mv else None,
        idempotency_key=idempotency_key,
        status="CREATED",
        consent_reference=consent.id,
        body_site=payload.body_site,
        user_notes=payload.user_notes,
        is_ephemeral=(user is None) or (not payload.save_to_history),
    )
    db.add(screening)
    await db.flush()
    await _emit_event(db, screening.id, "CREATED", "Screening session created and consent recorded.")
    await record_audit(
        db,
        action="screening.created",
        resource_type="screening",
        resource_id=screening.id,
        actor_id=user.id if user else None,
        actor_email=user.email if user else None,
        ip_address=request.client.host if request.client else None,
    )
    await db.commit()

    full = await _get_authorized_screening(db, screening.id, user, guest_hash)
    result = _serialize_screening(full)
    if issued_guest_token:
        result["guest_token"] = issued_guest_token
    return result


@router.get("")
async def list_screenings(
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User | None, Depends(get_current_user_optional)] = None,
    guest_hash: Annotated[str | None, Depends(get_guest_token_hash)] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(12, ge=1, le=50),
    search: str | None = None,
    predicted_class: str | None = None,
    status_filter: str | None = Query(None, alias="status"),
    date_from: str | None = None,
    date_to: str | None = None,
):
    if user is None and guest_hash is None:
        return {"items": [], "total": 0, "page": page, "page_size": page_size}

    base = select(Screening).where(Screening.deleted_at.is_(None))
    if user is not None:
        base = base.where(Screening.owner_id == user.id)
    else:
        base = base.where(Screening.guest_session_hash == guest_hash)

    if predicted_class:
        base = base.where(Screening.predicted_class == predicted_class)
    if status_filter:
        base = base.where(Screening.status == status_filter)
    if search:
        like = f"%{search.strip()}%"
        base = base.where(
            (Screening.id.ilike(like))
            | (Screening.predicted_class.ilike(like))
            | (Screening.body_site.ilike(like))
            | (Screening.user_notes.ilike(like))
        )
    if date_from:
        try:
            dt = datetime.fromisoformat(date_from)
            base = base.where(Screening.created_at >= dt)
        except ValueError:
            pass
    if date_to:
        try:
            dt = datetime.fromisoformat(date_to)
            base = base.where(Screening.created_at <= dt)
        except ValueError:
            pass

    count_q = select(func.count()).select_from(base.subquery())
    total = (await db.execute(count_q)).scalar_one()

    stmt = (
        base.options(
            selectinload(Screening.predictions),
            selectinload(Screening.images),
            selectinload(Screening.quality_assessment),
            selectinload(Screening.explanation),
            selectinload(Screening.reports),
            selectinload(Screening.events),
            selectinload(Screening.model_version),
        )
        .order_by(desc(Screening.created_at))
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    rows = (await db.execute(stmt)).scalars().all()
    return {
        "items": [_serialize_screening(r) for r in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/{screening_id}")
async def get_screening(
    screening_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User | None, Depends(get_current_user_optional)] = None,
    guest_hash: Annotated[str | None, Depends(get_guest_token_hash)] = None,
):
    screening = await _get_authorized_screening(db, screening_id, user, guest_hash)
    return _serialize_screening(screening)


@router.patch("/{screening_id}/share")
async def update_sharing(
    screening_id: str,
    payload: ShareScreeningRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User | None, Depends(get_current_user_optional)] = None,
    guest_hash: Annotated[str | None, Depends(get_guest_token_hash)] = None,
):
    screening = await _get_authorized_screening(db, screening_id, user, guest_hash, allow_reviewer=False)
    screening.shared_for_review = payload.shared_for_review
    await record_audit(
        db,
        action="screening.sharing_updated",
        resource_type="screening",
        resource_id=screening.id,
        actor_id=user.id if user else None,
        actor_email=user.email if user else None,
        metadata={"shared_for_review": payload.shared_for_review},
    )
    await db.commit()
    return {"id": screening.id, "shared_for_review": screening.shared_for_review}


@router.delete("/{screening_id}")
async def delete_screening(
    screening_id: str,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User | None, Depends(get_current_user_optional)] = None,
    guest_hash: Annotated[str | None, Depends(get_guest_token_hash)] = None,
):
    screening = await _get_authorized_screening(db, screening_id, user, guest_hash, allow_reviewer=False)

    # Remove stored binaries (original, heatmaps, PDFs)
    for img in screening.images:
        storage_service.delete_key(img.storage_key)
    if screening.explanation:
        if screening.explanation.heatmap_storage_key:
            storage_service.delete_key(screening.explanation.heatmap_storage_key)
        if screening.explanation.overlay_storage_key:
            storage_service.delete_key(screening.explanation.overlay_storage_key)
    for rep in screening.reports:
        storage_service.delete_key(rep.storage_key)

    await db.delete(screening)
    await record_audit(
        db,
        action="screening.deleted",
        resource_type="screening",
        resource_id=screening_id,
        actor_id=user.id if user else None,
        actor_email=user.email if user else None,
        ip_address=request.client.host if request.client else None,
    )
    await db.commit()
    return {"status": "deleted", "id": screening_id}


@router.post("/{screening_id}/image")
async def upload_screening_image(
    screening_id: str,
    file: Annotated[UploadFile, File(...)],
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User | None, Depends(get_current_user_optional)] = None,
    guest_hash: Annotated[str | None, Depends(get_guest_token_hash)] = None,
):
    settings = get_settings()
    screening = await _get_authorized_screening(db, screening_id, user, guest_hash, allow_reviewer=False)

    raw_bytes = await file.read()
    screening.status = "VALIDATING"
    await _emit_event(db, screening.id, "VALIDATING", "Validating uploaded image format and safety limits.")

    q_result, decoded_img = quality_engine.assess(raw_bytes)
    screening.status = "QUALITY_CHECK"
    screening.image_quality_status = q_result.status
    await _emit_event(
        db,
        screening.id,
        "QUALITY_CHECK",
        f"Image quality assessment completed with status: {q_result.status}.",
        details={"status": q_result.status, "guidance": q_result.guidance},
    )

    # Replace any existing quality assessment
    if screening.quality_assessment:
        await db.delete(screening.quality_assessment)
        await db.flush()
    db.add(
        QualityAssessment(
            screening_id=screening.id,
            engine_version=q_result.engine_version,
            assessment_status=q_result.status,
            assessment_details=q_result.to_dict(),
        )
    )

    if q_result.status == "REJECTED" or decoded_img is None:
        screening.outcome = "IMAGE_QUALITY_REJECTED"
        screening.error_message = " ".join(q_result.guidance) or "Image failed quality validation."
        await db.commit()
        return {
            "screening_id": screening.id,
            "quality": q_result.to_dict(),
            "accepted": False,
        }

    # Strip EXIF metadata and store privately with randomized key
    clean_bytes, mime_type = strip_exif_and_encode(decoded_img, fmt="JPEG")
    key = storage_service.generate_key("originals", "jpg")
    checksum = storage_service.put_bytes(key, clean_bytes, mime_type)

    # Remove previous original images if retaken
    for old_img in list(screening.images):
        if old_img.image_type == "original":
            storage_service.delete_key(old_img.storage_key)
            await db.delete(old_img)

    retention_exp = (
        datetime.now(UTC) + timedelta(hours=settings.guest_retention_hours)
        if screening.is_ephemeral
        else None
    )
    db.add(
        ScreeningImage(
            screening_id=screening.id,
            storage_key=key,
            image_type="original",
            mime_type=mime_type,
            checksum=checksum,
            width=decoded_img.width,
            height=decoded_img.height,
            size_bytes=len(clean_bytes),
            retention_expiry=retention_exp,
        )
    )
    screening.outcome = None
    screening.error_message = None
    await db.commit()

    return {
        "screening_id": screening.id,
        "quality": q_result.to_dict(),
        "accepted": True,
        "image_url": f"/api/v1/screenings/{screening.id}/media/original",
    }


async def _run_analysis_pipeline(screening_id: str, generate_gradcam: bool = True) -> None:
    """Executes the full real inference + calibration + Grad-CAM pipeline with persisted stage events."""
    async with AsyncSessionLocal() as db:
        stmt = (
            select(Screening)
            .options(
                selectinload(Screening.images),
                selectinload(Screening.predictions),
                selectinload(Screening.explanation),
                selectinload(Screening.quality_assessment),
            )
            .where(Screening.id == screening_id)
        )
        screening = (await db.execute(stmt)).scalar_one_or_none()
        if screening is None:
            return

        job = ProcessingJob(
            screening_id=screening_id,
            job_type="screening_analysis",
            status="RUNNING",
            attempts=1,
            started_at=datetime.now(UTC),
        )
        db.add(job)
        await db.commit()

        try:
            if not inference_engine.is_ready:
                raise RuntimeError("Model inference runtime is currently unavailable.")

            orig_rec = next((i for i in screening.images if i.image_type == "original"), None)
            if orig_rec is None:
                raise ValueError("No validated image uploaded for this screening.")

            if screening_id in _CANCEL_FLAGS:
                screening.status = "CANCELLED"
                job.status = "CANCELLED"
                await _emit_event(db, screening_id, "CANCELLED", "Analysis cancelled by user.")
                await db.commit()
                return

            screening.status = "PREPROCESSING"
            await _emit_event(
                db,
                screening_id,
                "PREPROCESSING",
                "Applying exact square-pad 224x224 bicubic preprocessing and ImageNet normalization.",
            )
            await db.commit()

            img_bytes = storage_service.get_bytes(orig_rec.storage_key)
            pil_img = Image.open(io.BytesIO(img_bytes)).convert("RGB")

            screening.status = "INFERENCE"
            await _emit_event(
                db,
                screening_id,
                "INFERENCE",
                f"Running {inference_engine.architecture} forward pass on {inference_engine.device}.",
            )
            await db.commit()

            inf_out = await asyncio.wait_for(
                inference_engine.predict(pil_img),
                timeout=get_settings().inference_timeout_seconds,
            )

            if screening_id in _CANCEL_FLAGS:
                screening.status = "CANCELLED"
                job.status = "CANCELLED"
                await _emit_event(db, screening_id, "CANCELLED", "Analysis cancelled by user.")
                await db.commit()
                return

            screening.status = "CALIBRATING"
            await _emit_event(
                db,
                screening_id,
                "CALIBRATING",
                f"Applied temperature scaling (T={inf_out.temperature:.3f}) and evaluated abstention threshold.",
                details={
                    "outcome": inf_out.outcome,
                    "calibrated_confidence": round(inf_out.calibrated_confidence, 4),
                    "duration_ms": inf_out.duration_ms,
                },
            )

            # Persist calibrated predictions
            for old_p in list(screening.predictions):
                await db.delete(old_p)
            await db.flush()

            for p in inf_out.predictions:
                db.add(
                    ScreeningPrediction(
                        screening_id=screening.id,
                        class_index=p.class_index,
                        class_label=p.class_label,
                        probability=p.probability,
                        ranking=p.ranking,
                    )
                )

            screening.outcome = inf_out.outcome
            screening.predicted_class = inf_out.predicted_class
            screening.calibrated_confidence = inf_out.calibrated_confidence
            screening.inference_duration_ms = inf_out.duration_ms
            await db.commit()

            # Grad-CAM explainability (error-isolated so valid classification is preserved!)
            if generate_gradcam:
                screening.status = "EXPLAINABILITY"
                await _emit_event(
                    db,
                    screening_id,
                    "EXPLAINABILITY",
                    "Computing gradient-weighted class activation map (Grad-CAM).",
                )
                await db.commit()

                if screening.explanation:
                    await db.delete(screening.explanation)
                    await db.flush()

                try:
                    cam_out = await gradcam_engine.generate(
                        engine=inference_engine,
                        original_image=pil_img,
                        input_tensor_cpu=inf_out.input_tensor,
                        target_index=inf_out.predicted_index,
                        target_class=inf_out.predicted_class,
                        letterbox=inf_out.letterbox,
                    )
                    heat_key = storage_service.generate_key("gradcam", "png")
                    overlay_key = storage_service.generate_key("gradcam", "png")
                    storage_service.put_bytes(heat_key, cam_out.heatmap_png, "image/png")
                    storage_service.put_bytes(overlay_key, cam_out.overlay_png, "image/png")

                    db.add(
                        ExplainabilityResult(
                            screening_id=screening.id,
                            method="gradcam",
                            target_class=cam_out.target_class,
                            target_layer=cam_out.target_layer,
                            heatmap_storage_key=heat_key,
                            overlay_storage_key=overlay_key,
                            status="COMPLETED",
                            duration_ms=cam_out.duration_ms,
                        )
                    )
                except Exception as cam_exc:
                    logger.error("gradcam_failed", screening_id=screening_id, error=str(cam_exc))
                    db.add(
                        ExplainabilityResult(
                            screening_id=screening.id,
                            method="gradcam",
                            target_class=inf_out.predicted_class,
                            target_layer="unavailable",
                            status="FAILED",
                            error_message="Visual explanation could not be generated; classification remains valid.",
                        )
                    )

            screening.status = "COMPLETED"
            screening.completed_at = datetime.now(UTC)
            job.status = "COMPLETED"
            job.finished_at = datetime.now(UTC)
            await _emit_event(
                db,
                screening_id,
                "COMPLETED",
                "Screening analysis completed.",
                details={"outcome": screening.outcome, "predicted_class": screening.predicted_class},
            )
            await db.commit()

        except Exception as exc:
            logger.error("screening_analysis_failed", screening_id=screening_id, error=str(exc))
            screening.status = "FAILED"
            screening.outcome = "ANALYSIS_FAILED"
            screening.error_message = str(exc)
            job.status = "FAILED"
            job.error_message = str(exc)
            job.finished_at = datetime.now(UTC)
            await _emit_event(db, screening_id, "FAILED", f"Analysis failed: {exc}")
            await db.commit()
        finally:
            _CANCEL_FLAGS.discard(screening_id)


@router.post("/{screening_id}/analyze")
async def analyze_screening(
    screening_id: str,
    payload: AnalyzeRequest | None = None,
    db: AsyncSession = Depends(get_db),
    user: User | None = Depends(get_current_user_optional),
    guest_hash: str | None = Depends(get_guest_token_hash),
):
    opts = payload or AnalyzeRequest()
    screening = await _get_authorized_screening(db, screening_id, user, guest_hash, allow_reviewer=False)

    if not inference_engine.is_ready:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Analysis is temporarily unavailable because the model runtime is not initialized.",
        )

    if screening.image_quality_status == "REJECTED":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot analyze a rejected image. Please upload a clearer nail photograph.",
        )

    orig_rec = next((i for i in screening.images if i.image_type == "original"), None)
    if orig_rec is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please upload an image before starting analysis.",
        )

    if screening.status in ("PREPROCESSING", "INFERENCE", "CALIBRATING", "EXPLAINABILITY"):
        return {"screening_id": screening.id, "status": screening.status, "already_running": True}

    _CANCEL_FLAGS.discard(screening_id)
    if opts.sync:
        await _run_analysis_pipeline(screening_id, generate_gradcam=opts.generate_gradcam)
        async with AsyncSessionLocal() as fresh_db:
            fresh = await _get_authorized_screening(fresh_db, screening_id, user, guest_hash)
            return _serialize_screening(fresh)

    asyncio.create_task(_run_analysis_pipeline(screening_id, generate_gradcam=opts.generate_gradcam))
    return {"screening_id": screening.id, "status": "QUEUED"}


@router.get("/{screening_id}/status")
async def get_screening_status(
    screening_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User | None, Depends(get_current_user_optional)] = None,
    guest_hash: Annotated[str | None, Depends(get_guest_token_hash)] = None,
):
    screening = await _get_authorized_screening(db, screening_id, user, guest_hash)
    return {
        "screening_id": screening.id,
        "status": screening.status,
        "outcome": screening.outcome,
        "error_message": screening.error_message,
        "events": [
            {
                "id": e.id,
                "stage": e.stage,
                "message": e.message,
                "details": e.details,
                "created_at": e.created_at.isoformat() if e.created_at else None,
            }
            for e in screening.events
        ],
    }


@router.get("/{screening_id}/events")
async def stream_screening_events(
    screening_id: str,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User | None, Depends(get_current_user_optional)] = None,
    guest_hash: Annotated[str | None, Depends(get_guest_token_hash)] = None,
):
    screening = await _get_authorized_screening(db, screening_id, user, guest_hash)
    existing_events = [
        {
            "id": e.id,
            "screening_id": screening_id,
            "stage": e.stage,
            "message": e.message,
            "details": e.details,
            "created_at": e.created_at.isoformat() if e.created_at else None,
        }
        for e in screening.events
    ]
    current_status = screening.status

    async def event_generator():
        seen_ids = set()
        for evt in existing_events:
            seen_ids.add(evt["id"])
            yield f"data: {json.dumps(evt)}\n\n"

        if current_status in ("COMPLETED", "FAILED", "CANCELLED"):
            return

        q: asyncio.Queue = asyncio.Queue(maxsize=64)
        _EVENT_QUEUES.setdefault(screening_id, []).append(q)
        try:
            while True:
                if await request.is_disconnected():
                    break
                try:
                    evt = await asyncio.wait_for(q.get(), timeout=15.0)
                    if evt["id"] not in seen_ids:
                        seen_ids.add(evt["id"])
                        yield f"data: {json.dumps(evt)}\n\n"
                    if evt["stage"] in ("COMPLETED", "FAILED", "CANCELLED"):
                        break
                except TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            if screening_id in _EVENT_QUEUES and q in _EVENT_QUEUES[screening_id]:
                _EVENT_QUEUES[screening_id].remove(q)

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.post("/{screening_id}/cancel")
async def cancel_screening(
    screening_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User | None, Depends(get_current_user_optional)] = None,
    guest_hash: Annotated[str | None, Depends(get_guest_token_hash)] = None,
):
    screening = await _get_authorized_screening(db, screening_id, user, guest_hash, allow_reviewer=False)
    if screening.status in ("COMPLETED", "FAILED", "CANCELLED"):
        return {"screening_id": screening.id, "status": screening.status}
    _CANCEL_FLAGS.add(screening_id)
    screening.status = "CANCELLED"
    await _emit_event(db, screening.id, "CANCELLED", "Screening cancelled by user.")
    await db.commit()
    return {"screening_id": screening.id, "status": "CANCELLED"}


@router.get("/{screening_id}/predictions")
async def get_predictions(
    screening_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User | None, Depends(get_current_user_optional)] = None,
    guest_hash: Annotated[str | None, Depends(get_guest_token_hash)] = None,
):
    s = await _get_authorized_screening(db, screening_id, user, guest_hash)
    return {
        "screening_id": s.id,
        "outcome": s.outcome,
        "predicted_class": s.predicted_class,
        "calibrated_confidence": s.calibrated_confidence,
        "predictions": [
            {
                "class_index": p.class_index,
                "class_label": p.class_label,
                "probability": p.probability,
                "ranking": p.ranking,
            }
            for p in sorted(s.predictions, key=lambda x: x.ranking)
        ],
    }


@router.get("/{screening_id}/quality")
async def get_quality(
    screening_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User | None, Depends(get_current_user_optional)] = None,
    guest_hash: Annotated[str | None, Depends(get_guest_token_hash)] = None,
):
    s = await _get_authorized_screening(db, screening_id, user, guest_hash)
    if not s.quality_assessment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No quality assessment available.")
    return s.quality_assessment.assessment_details


@router.get("/{screening_id}/explanation")
async def get_explanation(
    screening_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User | None, Depends(get_current_user_optional)] = None,
    guest_hash: Annotated[str | None, Depends(get_guest_token_hash)] = None,
):
    s = await _get_authorized_screening(db, screening_id, user, guest_hash)
    if not s.explanation:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No explanation generated yet.")
    return _serialize_screening(s)["explanation"]


@router.post("/{screening_id}/explanation")
async def generate_explanation(
    screening_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User | None, Depends(get_current_user_optional)] = None,
    guest_hash: Annotated[str | None, Depends(get_guest_token_hash)] = None,
):
    s = await _get_authorized_screening(db, screening_id, user, guest_hash, allow_reviewer=False)
    if not inference_engine.is_ready:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Model runtime unavailable.")
    orig_rec = next((i for i in s.images if i.image_type == "original"), None)
    if not orig_rec or not s.predictions:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Run screening inference first.")

    img_bytes = storage_service.get_bytes(orig_rec.storage_key)
    pil_img = Image.open(io.BytesIO(img_bytes)).convert("RGB")
    tensor_cpu, letterbox = inference_engine.preprocess(pil_img)
    top = sorted(s.predictions, key=lambda x: x.ranking)[0]

    cam_out = await gradcam_engine.generate(
        engine=inference_engine,
        original_image=pil_img,
        input_tensor_cpu=tensor_cpu,
        target_index=top.class_index,
        target_class=top.class_label,
        letterbox=letterbox,
    )
    heat_key = storage_service.generate_key("gradcam", "png")
    overlay_key = storage_service.generate_key("gradcam", "png")
    storage_service.put_bytes(heat_key, cam_out.heatmap_png, "image/png")
    storage_service.put_bytes(overlay_key, cam_out.overlay_png, "image/png")

    if s.explanation:
        if s.explanation.heatmap_storage_key:
            storage_service.delete_key(s.explanation.heatmap_storage_key)
        if s.explanation.overlay_storage_key:
            storage_service.delete_key(s.explanation.overlay_storage_key)
        await db.delete(s.explanation)
        await db.flush()

    db.add(
        ExplainabilityResult(
            screening_id=s.id,
            method="gradcam",
            target_class=cam_out.target_class,
            target_layer=cam_out.target_layer,
            heatmap_storage_key=heat_key,
            overlay_storage_key=overlay_key,
            status="COMPLETED",
            duration_ms=cam_out.duration_ms,
        )
    )
    await db.commit()
    fresh = await _get_authorized_screening(db, screening_id, user, guest_hash)
    return _serialize_screening(fresh)["explanation"]


@router.get("/{screening_id}/media/{kind}")
async def get_screening_media(
    screening_id: str,
    kind: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User | None, Depends(get_current_user_optional)] = None,
    guest_hash: Annotated[str | None, Depends(get_guest_token_hash)] = None,
):
    s = await _get_authorized_screening(db, screening_id, user, guest_hash)
    storage_key: str | None = None
    media_type = "image/jpeg"

    if kind == "original":
        rec = next((i for i in s.images if i.image_type == "original"), None)
        if rec:
            storage_key = rec.storage_key
            media_type = rec.mime_type
    elif kind == "heatmap" and s.explanation and s.explanation.heatmap_storage_key:
        storage_key = s.explanation.heatmap_storage_key
        media_type = "image/png"
    elif kind == "overlay" and s.explanation and s.explanation.overlay_storage_key:
        storage_key = s.explanation.overlay_storage_key
        media_type = "image/png"

    if not storage_key:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Media '{kind}' not found.")

    data = storage_service.get_bytes(storage_key)
    return Response(
        content=data,
        media_type=media_type,
        headers={"Cache-Control": "private, max-age=300"},
    )


async def _ensure_report(db: AsyncSession, s: Screening, user: User | None) -> tuple[bytes, Report]:
    if s.reports:
        latest = sorted(s.reports, key=lambda r: r.created_at)[-1]
        if latest.report_version == REPORT_VERSION:
            try:
                data = storage_service.get_bytes(latest.storage_key)
                return data, latest
            except FileNotFoundError:
                pass

    orig_rec = next((i for i in s.images if i.image_type == "original"), None)
    orig_bytes = storage_service.get_bytes(orig_rec.storage_key) if orig_rec else None
    overlay_bytes = (
        storage_service.get_bytes(s.explanation.overlay_storage_key)
        if s.explanation and s.explanation.overlay_storage_key
        else None
    )

    pdf_bytes = generate_screening_pdf(
        screening_id=s.id,
        created_at=s.created_at or datetime.now(UTC),
        outcome=s.outcome,
        predicted_class=s.predicted_class,
        calibrated_confidence=s.calibrated_confidence,
        predictions=[
            {
                "class_index": p.class_index,
                "class_label": p.class_label,
                "probability": p.probability,
                "ranking": p.ranking,
            }
            for p in sorted(s.predictions, key=lambda x: x.ranking)
        ],
        quality_status=s.image_quality_status,
        quality_details=s.quality_assessment.assessment_details if s.quality_assessment else None,
        model_architecture=s.model_version.architecture if s.model_version else inference_engine.architecture,
        model_version=s.model_version.version if s.model_version else inference_engine.model_version,
        inference_duration_ms=s.inference_duration_ms,
        original_image_bytes=orig_bytes,
        overlay_image_bytes=overlay_bytes,
        user_display_name=user.display_name if user else None,
        body_site=s.body_site,
    )
    key = storage_service.generate_key("reports", "pdf")
    checksum = storage_service.put_bytes(key, pdf_bytes, "application/pdf")
    rep = Report(
        screening_id=s.id,
        report_version=REPORT_VERSION,
        storage_key=key,
        checksum=checksum,
    )
    db.add(rep)
    await db.commit()
    await db.refresh(rep)
    return pdf_bytes, rep


@router.post("/{screening_id}/report")
async def create_report(
    screening_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User | None, Depends(get_current_user_optional)] = None,
    guest_hash: Annotated[str | None, Depends(get_guest_token_hash)] = None,
):
    s = await _get_authorized_screening(db, screening_id, user, guest_hash)
    if s.status != "COMPLETED":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Screening must be completed first.")
    _, rep = await _ensure_report(db, s, user)
    return {
        "report_id": rep.id,
        "screening_id": s.id,
        "checksum": rep.checksum,
        "download_url": f"/api/v1/screenings/{s.id}/report",
    }


@router.get("/{screening_id}/report")
async def download_report(
    screening_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User | None, Depends(get_current_user_optional)] = None,
    guest_hash: Annotated[str | None, Depends(get_guest_token_hash)] = None,
):
    s = await _get_authorized_screening(db, screening_id, user, guest_hash)
    if s.status != "COMPLETED":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Screening must be completed first.")
    pdf_bytes, _ = await _ensure_report(db, s, user)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="NailScan-AI-Report-{s.id[:8]}.pdf"',
            "Cache-Control": "private, no-store",
        },
    )
