from __future__ import annotations

from pathlib import Path
from typing import Annotated, Any

import numpy as np
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.core.registry import agent_registry
from app.core.config import get_settings
from app.database.base import get_db
from app.database.models import (
    AgentExecution,
    AgentWorkflowRun,
    ApplicationSetting,
    AuditLog,
    KnowledgeSource,
    ModelVersion,
    Role,
    Screening,
    ScreeningRule,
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


# =============================================================================
# PHASE II — MULTI-AGENT OPERATIONS, KNOWLEDGE & SCREENING RULES ADMIN APIs
# =============================================================================


class CreateKnowledgeSourceRequest(BaseModel):
    title: str
    organization: str
    source_url: str
    publication_date: str | None = None
    review_status: str = "PENDING_REVIEW"


class UpdateRuleRequest(BaseModel):
    approval_status: str | None = None
    active: bool | None = None


@router.get("/agents")
async def list_registered_agents(
    admin: Annotated[User, Depends(require_roles("admin"))],
):
    return {"items": [m.model_dump() for m in agent_registry.list_metadata()]}


@router.get("/agents/health")
async def get_agents_health(
    admin: Annotated[User, Depends(require_roles("admin"))],
):
    health = await agent_registry.health_summary()
    return {
        "overall_healthy": all(h.healthy for h in health),
        "items": [h.model_dump() for h in health],
    }


@router.get("/workflows")
async def list_workflows(
    db: Annotated[AsyncSession, Depends(get_db)],
    admin: Annotated[User, Depends(require_roles("admin"))],
    status_filter: str | None = Query(None, alias="status"),
    limit: int = Query(50, ge=1, le=200),
):
    stmt = select(AgentWorkflowRun).order_by(desc(AgentWorkflowRun.started_at)).limit(limit)
    if status_filter:
        stmt = stmt.where(AgentWorkflowRun.status == status_filter)
    rows = (await db.execute(stmt)).scalars().all()
    return {
        "items": [
            {
                "id": w.id,
                "screening_id": w.screening_id,
                "workflow_version": w.workflow_version,
                "status": w.status,
                "trace_id": w.trace_id,
                "duration_ms": w.duration_ms,
                "retry_count": w.retry_count,
                "summary": w.summary_payload,
                "started_at": w.started_at.isoformat() if w.started_at else None,
                "completed_at": w.completed_at.isoformat() if w.completed_at else None,
            }
            for w in rows
        ]
    }


@router.get("/workflows/{workflow_id}")
async def get_workflow_detail(
    workflow_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    admin: Annotated[User, Depends(require_roles("admin"))],
):
    w = (await db.execute(select(AgentWorkflowRun).where(AgentWorkflowRun.id == workflow_id))).scalar_one_or_none()
    if w is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workflow run not found.")
    execs = (
        await db.execute(
            select(AgentExecution)
            .where(AgentExecution.workflow_run_id == w.id)
            .order_by(AgentExecution.started_at)
        )
    ).scalars().all()
    return {
        "id": w.id,
        "screening_id": w.screening_id,
        "workflow_version": w.workflow_version,
        "status": w.status,
        "trace_id": w.trace_id,
        "duration_ms": w.duration_ms,
        "retry_count": w.retry_count,
        "summary": w.summary_payload,
        "executions": [
            {
                "id": e.id,
                "agent_key": e.agent_key,
                "agent_name": e.agent_name,
                "status": e.status,
                "duration_ms": e.duration_ms,
                "error_code": e.error_code,
                "retry_count": e.retry_count,
            }
            for e in execs
        ],
    }


@router.get("/agent-metrics")
async def get_agent_metrics(
    db: Annotated[AsyncSession, Depends(get_db)],
    admin: Annotated[User, Depends(require_roles("admin"))],
):
    runs = (await db.execute(select(AgentWorkflowRun))).scalars().all()
    execs = (await db.execute(select(AgentExecution))).scalars().all()

    total_wf = len(runs)
    succeeded_wf = sum(1 for r in runs if r.status == "COMPLETED")
    partial_wf = sum(1 for r in runs if r.status == "COMPLETED_WITH_WARNINGS")
    rejected_wf = sum(1 for r in runs if r.status == "REJECTED")
    failed_wf = sum(1 for r in runs if r.status == "FAILED")
    active_wf = sum(1 for r in runs if r.status in ("CREATED", "VALIDATING", "RUNNING"))

    per_agent: dict[str, list[AgentExecution]] = {}
    for ex in execs:
        per_agent.setdefault(ex.agent_key, []).append(ex)

    agent_stats = []
    for key, rows in sorted(per_agent.items()):
        durations = [r.duration_ms for r in rows if r.duration_ms is not None and r.status != "SKIPPED"]
        succ = sum(1 for r in rows if r.status == "SUCCEEDED")
        fail = sum(1 for r in rows if r.status in ("FAILED", "TIMED_OUT"))
        skip = sum(1 for r in rows if r.status == "SKIPPED")
        retries = sum(r.retry_count for r in rows)
        denom = max(1, succ + fail)
        agent_stats.append(
            {
                "agent_key": key,
                "agent_name": rows[0].agent_name,
                "executions": len(rows),
                "succeeded": succ,
                "failed": fail,
                "skipped": skip,
                "retries": retries,
                "success_rate": round(succ / denom, 4),
                "avg_latency_ms": round(float(np.mean(durations)), 1) if durations else None,
                "p50_latency_ms": round(float(np.percentile(durations, 50)), 1) if durations else None,
                "p95_latency_ms": round(float(np.percentile(durations, 95)), 1) if durations else None,
            }
        )

    return {
        "workflows": {
            "total": total_wf,
            "completed": succeeded_wf,
            "completed_with_warnings": partial_wf,
            "rejected": rejected_wf,
            "failed": failed_wf,
            "active": active_wf,
        },
        "agents": agent_stats,
        "privacy_note": "Aggregated operational metrics only. Private participant images are never exposed.",
    }


@router.get("/knowledge/sources")
async def admin_list_knowledge_sources(
    db: Annotated[AsyncSession, Depends(get_db)],
    admin: Annotated[User, Depends(require_roles("admin"))],
):
    rows = (await db.execute(select(KnowledgeSource))).scalars().all()
    return {
        "items": [
            {
                "id": s.id,
                "title": s.title,
                "organization": s.organization,
                "source_url": s.source_url,
                "publication_date": s.publication_date,
                "content_version": s.content_version,
                "review_status": s.review_status,
                "retrieved_at": s.retrieved_at.isoformat() if s.retrieved_at else None,
            }
            for s in rows
        ]
    }


@router.post("/knowledge/sources", status_code=status.HTTP_201_CREATED)
async def admin_create_knowledge_source(
    payload: CreateKnowledgeSourceRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    admin: Annotated[User, Depends(require_roles("admin"))],
):
    src = KnowledgeSource(
        title=payload.title.strip(),
        organization=payload.organization.strip(),
        source_url=payload.source_url.strip(),
        publication_date=payload.publication_date,
        review_status=payload.review_status,
    )
    db.add(src)
    await db.flush()
    await record_audit(
        db,
        action="admin.knowledge_source_added",
        resource_type="knowledge_source",
        resource_id=src.id,
        actor_id=admin.id,
        actor_email=admin.email,
        metadata={"title": src.title, "organization": src.organization},
    )
    await db.commit()
    return {"id": src.id, "title": src.title, "review_status": src.review_status}


@router.get("/screening-rules")
async def admin_list_screening_rules(
    db: Annotated[AsyncSession, Depends(get_db)],
    admin: Annotated[User, Depends(require_roles("admin"))],
):
    rows = (await db.execute(select(ScreeningRule))).scalars().all()
    return {
        "items": [
            {
                "id": r.id,
                "rule_key": r.rule_key,
                "rule_version": r.rule_version,
                "source_reference": r.source_reference,
                "approval_status": r.approval_status,
                "active": r.active,
                "rule_definition": r.rule_definition,
            }
            for r in rows
        ]
    }


@router.patch("/screening-rules/{rule_id}")
async def admin_update_screening_rule(
    rule_id: str,
    payload: UpdateRuleRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    admin: Annotated[User, Depends(require_roles("admin"))],
):
    r = (await db.execute(select(ScreeningRule).where(ScreeningRule.id == rule_id))).scalar_one_or_none()
    if r is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Screening rule not found.")
    if payload.approval_status is not None:
        r.approval_status = payload.approval_status
    if payload.active is not None:
        r.active = payload.active
    await record_audit(
        db,
        action="admin.screening_rule_updated",
        resource_type="screening_rule",
        resource_id=r.id,
        actor_id=admin.id,
        actor_email=admin.email,
        metadata={"approval_status": r.approval_status, "active": r.active},
    )
    await db.commit()
    return {"id": r.id, "rule_key": r.rule_key, "approval_status": r.approval_status, "active": r.active}

