from __future__ import annotations

from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.database.base import get_db
from app.database.models import (
    ApplicationSetting,
    AuditLog,
    ModelVersion,
    Role,
    Screening,
    User,
    UserRole,
)
from app.modules.audit.service import record_audit
from app.modules.auth.dependencies import get_user_roles, require_roles
from app.modules.inference.engine import inference_engine

router = APIRouter(prefix="/admin", tags=["Administration"])


class UpdateUserRoleRequest(BaseModel):
    role: str


class UpdateUserStatusRequest(BaseModel):
    account_status: str


class UpdateSettingRequest(BaseModel):
    value: dict[str, Any]


@router.get("/users")
async def list_users(
    db: Annotated[AsyncSession, Depends(get_db)],
    admin: Annotated[User, Depends(require_roles("admin"))],
):
    users = (await db.execute(select(User).order_by(desc(User.created_at)))).scalars().all()
    return {
        "items": [
            {
                "id": u.id,
                "email": u.email,
                "display_name": u.display_name,
                "account_status": u.account_status,
                "roles": get_user_roles(u),
                "created_at": u.created_at.isoformat() if u.created_at else None,
            }
            for u in users
        ]
    }


@router.patch("/users/{user_id}/role")
async def update_user_role(
    user_id: str,
    payload: UpdateUserRoleRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    admin: Annotated[User, Depends(require_roles("admin"))],
):
    role_res = await db.execute(select(Role).where(Role.name == payload.role))
    role = role_res.scalar_one_or_none()
    if role is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unknown role.")

    u_res = await db.execute(select(User).where(User.id == user_id))
    target = u_res.scalar_one_or_none()
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    existing = await db.execute(
        select(UserRole).where(UserRole.user_id == user_id, UserRole.role_id == role.id)
    )
    if existing.scalar_one_or_none() is None:
        db.add(UserRole(user_id=user_id, role_id=role.id))

    await record_audit(
        db,
        action="admin.user_role_assigned",
        resource_type="user",
        resource_id=user_id,
        actor_id=admin.id,
        actor_email=admin.email,
        metadata={"role": payload.role},
    )
    await db.commit()
    return {"user_id": user_id, "role_added": payload.role}


@router.patch("/users/{user_id}/status")
async def update_user_status(
    user_id: str,
    payload: UpdateUserStatusRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    admin: Annotated[User, Depends(require_roles("admin"))],
):
    if payload.account_status not in ("active", "suspended"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid status.")
    if user_id == admin.id and payload.account_status != "active":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot suspend your own account.")

    u_res = await db.execute(select(User).where(User.id == user_id))
    target = u_res.scalar_one_or_none()
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    target.account_status = payload.account_status
    await record_audit(
        db,
        action="admin.user_status_updated",
        resource_type="user",
        resource_id=user_id,
        actor_id=admin.id,
        actor_email=admin.email,
        metadata={"account_status": payload.account_status},
    )
    await db.commit()
    return {"user_id": user_id, "account_status": target.account_status}


@router.get("/models")
async def list_models(
    db: Annotated[AsyncSession, Depends(get_db)],
    admin: Annotated[User, Depends(require_roles("admin"))],
):
    models = (await db.execute(select(ModelVersion).order_by(desc(ModelVersion.is_champion)))).scalars().all()
    return {
        "runtime_active_version": inference_engine.model_version,
        "runtime_ready": inference_engine.is_ready,
        "items": [
            {
                "id": m.id,
                "model_name": m.model_name,
                "architecture": m.architecture,
                "version": m.version,
                "artifact_checksum": m.artifact_checksum,
                "artifact_location": m.artifact_location,
                "metrics": m.metrics,
                "activation_status": m.activation_status,
                "is_champion": m.is_champion,
                "created_at": m.created_at.isoformat() if m.created_at else None,
            }
            for m in models
        ],
    }


@router.post("/models/{model_id}/activate")
async def activate_model(
    model_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    admin: Annotated[User, Depends(require_roles("admin"))],
):
    res = await db.execute(select(ModelVersion).where(ModelVersion.id == model_id))
    target = res.scalar_one_or_none()
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Model version not found.")

    # Resolve trusted artifact path inside artifacts/models
    ckpt_name = Path(target.artifact_location).name
    ckpt_path = get_settings().resolved_artifacts_dir / "models" / ckpt_name
    if not ckpt_path.exists():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Trusted model artifact file not found: {ckpt_name}",
        )

    try:
        inference_engine.initialize(
            checkpoint_path=ckpt_path,
            architecture_override=target.architecture,
            version_label=target.version,
            expected_sha256=target.artifact_checksum,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to load model version '{target.version}': {exc}",
        )

    all_models = (await db.execute(select(ModelVersion))).scalars().all()
    for m in all_models:
        if m.id == target.id:
            m.activation_status = "active"
        elif m.activation_status == "active":
            m.activation_status = "previous_active"

    await record_audit(
        db,
        action="admin.model_activated",
        resource_type="model_version",
        resource_id=target.id,
        actor_id=admin.id,
        actor_email=admin.email,
        metadata={"version": target.version, "architecture": target.architecture},
    )
    await db.commit()
    return {"status": "activated", "version": target.version, "architecture": target.architecture}


@router.get("/analytics")
async def get_admin_analytics(
    db: Annotated[AsyncSession, Depends(get_db)],
    admin: Annotated[User, Depends(require_roles("admin"))],
):
    total_users = (await db.execute(select(func.count(User.id)))).scalar_one()
    total_screenings = (
        await db.execute(select(func.count(Screening.id)).where(Screening.deleted_at.is_(None)))
    ).scalar_one()
    completed_screenings = (
        await db.execute(
            select(func.count(Screening.id)).where(
                Screening.deleted_at.is_(None), Screening.status == "COMPLETED"
            )
        )
    ).scalar_one()
    uncertain_count = (
        await db.execute(
            select(func.count(Screening.id)).where(
                Screening.deleted_at.is_(None), Screening.outcome == "UNCERTAIN_PREDICTION"
            )
        )
    ).scalar_one()
    avg_duration = (
        await db.execute(
            select(func.avg(Screening.inference_duration_ms)).where(
                Screening.inference_duration_ms.is_not(None)
            )
        )
    ).scalar_one()

    class_dist_rows = (
        await db.execute(
            select(Screening.predicted_class, func.count(Screening.id))
            .where(Screening.deleted_at.is_(None), Screening.predicted_class.is_not(None))
            .group_by(Screening.predicted_class)
        )
    ).all()

    return {
        "total_users": total_users,
        "total_screenings": total_screenings,
        "completed_screenings": completed_screenings,
        "uncertain_screenings": uncertain_count,
        "avg_inference_duration_ms": round(float(avg_duration), 1) if avg_duration else None,
        "class_distribution": [
            {"class_label": row[0], "count": int(row[1])} for row in class_dist_rows
        ],
        "privacy_note": "Aggregate operational statistics only. Private participant images are excluded.",
    }


@router.get("/audit-logs")
async def get_audit_logs(
    db: Annotated[AsyncSession, Depends(get_db)],
    admin: Annotated[User, Depends(require_roles("admin"))],
    limit: int = Query(50, ge=1, le=200),
):
    logs = (
        await db.execute(select(AuditLog).order_by(desc(AuditLog.created_at)).limit(limit))
    ).scalars().all()
    return {
        "items": [
            {
                "id": entry.id,
                "actor_id": entry.actor_id,
                "actor_email": entry.actor_email,
                "action": entry.action,
                "resource_type": entry.resource_type,
                "resource_id": entry.resource_id,
                "status": entry.status,
                "ip_address": entry.ip_address,
                "metadata": entry.metadata_json,
                "created_at": entry.created_at.isoformat() if entry.created_at else None,
            }
            for entry in logs
        ]
    }


@router.get("/settings")
async def get_application_settings(
    db: Annotated[AsyncSession, Depends(get_db)],
    admin: Annotated[User, Depends(require_roles("admin"))],
):
    rows = (await db.execute(select(ApplicationSetting))).scalars().all()
    return {
        "items": [
            {
                "key": r.key,
                "value": r.value,
                "description": r.description,
                "updated_at": r.updated_at.isoformat() if r.updated_at else None,
            }
            for r in rows
        ]
    }


@router.patch("/settings/{key}")
async def update_application_setting(
    key: str,
    payload: UpdateSettingRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    admin: Annotated[User, Depends(require_roles("admin"))],
):
    res = await db.execute(select(ApplicationSetting).where(ApplicationSetting.key == key))
    row = res.scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Setting not found.")
    row.value = payload.value
    await record_audit(
        db,
        action="admin.setting_updated",
        resource_type="setting",
        resource_id=key,
        actor_id=admin.id,
        actor_email=admin.email,
        metadata={"value": payload.value},
    )
    await db.commit()
    return {"key": row.key, "value": row.value}
