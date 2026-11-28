from __future__ import annotations

import asyncio
import json
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.core.contracts import SymptomQuestionnaire
from app.agents.core.events import agent_event_bus
from app.agents.orchestrator.agent import master_orchestrator
from app.api.v1.screenings import _get_authorized_screening
from app.database.base import get_db
from app.database.models import AgentEvent, AgentExecution, AgentWorkflowRun, User, WorkflowCheckpoint
from app.modules.auth.dependencies import get_current_user_optional, get_guest_token_hash
from app.modules.storage.service import storage_service

router = APIRouter(prefix="/screenings", tags=["Multi-Agent Workflows"])


class StartWorkflowRequest(BaseModel):
    symptoms: SymptomQuestionnaire | None = None
    generate_gradcam: bool = True
    generate_report: bool = True
    sync: bool = False


async def _get_latest_workflow_run(db: AsyncSession, screening_id: str) -> AgentWorkflowRun | None:
    res = await db.execute(
        select(AgentWorkflowRun)
        .where(AgentWorkflowRun.screening_id == screening_id)
        .order_by(desc(AgentWorkflowRun.started_at))
        .limit(1)
    )
    return res.scalar_one_or_none()


async def _get_latest_checkpoint(db: AsyncSession, workflow_run_id: str) -> WorkflowCheckpoint | None:
    res = await db.execute(
        select(WorkflowCheckpoint)
        .where(WorkflowCheckpoint.workflow_run_id == workflow_run_id)
        .order_by(desc(WorkflowCheckpoint.checkpoint_version))
        .limit(1)
    )
    return res.scalar_one_or_none()


@router.post("/{screening_id}/workflow/start")
async def start_workflow(
    screening_id: str,
    payload: StartWorkflowRequest | None = None,
    db: AsyncSession = Depends(get_db),
    user: User | None = Depends(get_current_user_optional),
    guest_hash: str | None = Depends(get_guest_token_hash),
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
):
    opts = payload or StartWorkflowRequest()
    await _get_authorized_screening(db, screening_id, user, guest_hash, allow_reviewer=False)

    # Idempotency: return existing run if same key already initiated
    if idempotency_key:
        existing = (
            await db.execute(
                select(AgentWorkflowRun).where(
                    AgentWorkflowRun.screening_id == screening_id,
                    AgentWorkflowRun.idempotency_key == idempotency_key,
                )
            )
        ).scalar_one_or_none()
        if existing:
            return {
                "screening_id": screening_id,
                "workflow_run_id": existing.id,
                "status": existing.status,
                "trace_id": existing.trace_id,
                "idempotent_replay": True,
            }

    if opts.sync:
        state = await master_orchestrator.run_workflow(
            screening_id=screening_id,
            symptoms=opts.symptoms,
            generate_gradcam=opts.generate_gradcam,
            generate_report=opts.generate_report,
            idempotency_key=idempotency_key,
        )
        return state.model_dump(mode="json")

    asyncio.create_task(
        master_orchestrator.run_workflow(
            screening_id=screening_id,
            symptoms=opts.symptoms,
            generate_gradcam=opts.generate_gradcam,
            generate_report=opts.generate_report,
            idempotency_key=idempotency_key,
        )
    )
    return {"screening_id": screening_id, "status": "QUEUED"}


@router.get("/{screening_id}/workflow")
async def get_workflow(
    screening_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User | None, Depends(get_current_user_optional)] = None,
    guest_hash: Annotated[str | None, Depends(get_guest_token_hash)] = None,
):
    await _get_authorized_screening(db, screening_id, user, guest_hash)
    wf = await _get_latest_workflow_run(db, screening_id)
    if wf is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No workflow run found for this screening.")

    cp = await _get_latest_checkpoint(db, wf.id)
    execs = (
        await db.execute(
            select(AgentExecution)
            .where(AgentExecution.workflow_run_id == wf.id)
            .order_by(AgentExecution.started_at)
        )
    ).scalars().all()

    return {
        "workflow_run_id": wf.id,
        "screening_id": wf.screening_id,
        "workflow_version": wf.workflow_version,
        "status": wf.status,
        "trace_id": wf.trace_id,
        "started_at": wf.started_at.isoformat() if wf.started_at else None,
        "completed_at": wf.completed_at.isoformat() if wf.completed_at else None,
        "duration_ms": wf.duration_ms,
        "retry_count": wf.retry_count,
        "summary": wf.summary_payload,
        "state": cp.state_reference if cp else None,
        "checkpoint_version": cp.checkpoint_version if cp else 0,
        "agents": [
            {
                "execution_id": ex.id,
                "agent_key": ex.agent_key,
                "agent_name": ex.agent_name,
                "agent_version": ex.agent_version,
                "status": ex.status,
                "duration_ms": ex.duration_ms,
                "retry_count": ex.retry_count,
                "error_code": ex.error_code,
                "warnings": ex.warnings or [],
                "errors": ex.errors or [],
                "evidence_references": ex.evidence_references or [],
                "output": ex.output_reference,
                "started_at": ex.started_at.isoformat() if ex.started_at else None,
                "completed_at": ex.completed_at.isoformat() if ex.completed_at else None,
            }
            for ex in execs
        ],
    }


@router.get("/{screening_id}/workflow/agents")
async def get_workflow_agents(
    screening_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User | None, Depends(get_current_user_optional)] = None,
    guest_hash: Annotated[str | None, Depends(get_guest_token_hash)] = None,
):
    data = await get_workflow(screening_id, db, user, guest_hash)
    return {"workflow_run_id": data["workflow_run_id"], "agents": data["agents"]}


@router.get("/{screening_id}/workflow/events")
async def stream_workflow_events(
    screening_id: str,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User | None, Depends(get_current_user_optional)] = None,
    guest_hash: Annotated[str | None, Depends(get_guest_token_hash)] = None,
    last_event_id: Annotated[str | None, Header(alias="Last-Event-ID")] = None,
):
    await _get_authorized_screening(db, screening_id, user, guest_hash)
    wf = await _get_latest_workflow_run(db, screening_id)

    after_seq = 0
    if last_event_id and last_event_id.isdigit():
        after_seq = int(last_event_id)

    replayed: list[dict[str, Any]] = []
    wf_status = wf.status if wf else "CREATED"
    if wf:
        rows = (
            await db.execute(
                select(AgentEvent)
                .where(
                    AgentEvent.workflow_run_id == wf.id,
                    AgentEvent.sequence_number > after_seq,
                )
                .order_by(AgentEvent.sequence_number)
            )
        ).scalars().all()
        for r in rows:
            meta = r.public_metadata or {}
            replayed.append(
                {
                    "event_id": r.id,
                    "screening_id": screening_id,
                    "workflow_run_id": wf.id,
                    "execution_id": r.agent_execution_id,
                    "trace_id": meta.get("trace_id"),
                    "sequence_number": r.sequence_number,
                    "agent_id": meta.get("agent_id"),
                    "agent_name": meta.get("agent_name"),
                    "event_type": r.event_type,
                    "status": r.status,
                    "message": r.message,
                    "duration_ms": meta.get("duration_ms"),
                    "timestamp": r.created_at.isoformat() if r.created_at else None,
                    "safe_public_metadata": meta,
                }
            )

    terminal_statuses = {"COMPLETED", "COMPLETED_WITH_WARNINGS", "REJECTED", "FAILED", "CANCELLED"}

    async def event_stream():
        seen_seq = after_seq
        for evt in replayed:
            seen_seq = max(seen_seq, int(evt["sequence_number"]))
            yield f"id: {evt['sequence_number']}\ndata: {json.dumps(evt)}\n\n"

        if wf and wf_status in terminal_statuses:
            return

        q = agent_event_bus.subscribe(screening_id)
        try:
            while True:
                if await request.is_disconnected():
                    break
                try:
                    evt = await asyncio.wait_for(q.get(), timeout=15.0)
                    seq = int(evt.get("sequence_number", 0))
                    if seq > seen_seq:
                        seen_seq = seq
                        yield f"id: {seq}\ndata: {json.dumps(evt)}\n\n"
                    if evt.get("event_type") in (
                        "WORKFLOW_COMPLETED",
                        "WORKFLOW_COMPLETED_WITH_WARNINGS",
                        "WORKFLOW_FAILED",
                        "WORKFLOW_CANCELLED",
                    ):
                        break
                except TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            agent_event_bus.unsubscribe(screening_id, q)

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@router.post("/{screening_id}/workflow/cancel")
async def cancel_workflow(
    screening_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User | None, Depends(get_current_user_optional)] = None,
    guest_hash: Annotated[str | None, Depends(get_guest_token_hash)] = None,
):
    await _get_authorized_screening(db, screening_id, user, guest_hash, allow_reviewer=False)
    wf = await _get_latest_workflow_run(db, screening_id)
    if wf is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No active workflow found.")
    master_orchestrator.request_cancel(wf.id)
    return {"workflow_run_id": wf.id, "status": "CANCELLATION_REQUESTED"}


@router.post("/{screening_id}/workflow/retry")
async def retry_workflow(
    screening_id: str,
    sync: bool = False,
    db: AsyncSession = Depends(get_db),
    user: User | None = Depends(get_current_user_optional),
    guest_hash: str | None = Depends(get_guest_token_hash),
):
    await _get_authorized_screening(db, screening_id, user, guest_hash, allow_reviewer=False)
    wf = await _get_latest_workflow_run(db, screening_id)
    resume_id = wf.id if wf else None
    if sync:
        state = await master_orchestrator.run_workflow(
            screening_id=screening_id,
            resume_run_id=resume_id,
        )
        return state.model_dump(mode="json")

    asyncio.create_task(
        master_orchestrator.run_workflow(
            screening_id=screening_id,
            resume_run_id=resume_id,
        )
    )
    return {"screening_id": screening_id, "resume_run_id": resume_id, "status": "RETRYING"}


async def _get_agent_state_slot(
    db: AsyncSession,
    screening_id: str,
    slot_key: str,
    user: User | None,
    guest_hash: str | None,
) -> dict[str, Any]:
    await _get_authorized_screening(db, screening_id, user, guest_hash)
    wf = await _get_latest_workflow_run(db, screening_id)
    if wf is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workflow has not been executed yet.")
    cp = await _get_latest_checkpoint(db, wf.id)
    val = (cp.state_reference or {}).get(slot_key) if cp else None
    if val is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Agent output '{slot_key}' unavailable.")
    return val


@router.get("/{screening_id}/agents/quality")
async def get_agent_quality(
    screening_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User | None, Depends(get_current_user_optional)] = None,
    guest_hash: Annotated[str | None, Depends(get_guest_token_hash)] = None,
):
    return await _get_agent_state_slot(db, screening_id, "quality_result", user, guest_hash)


@router.get("/{screening_id}/agents/classification")
async def get_agent_classification(
    screening_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User | None, Depends(get_current_user_optional)] = None,
    guest_hash: Annotated[str | None, Depends(get_guest_token_hash)] = None,
):
    return await _get_agent_state_slot(db, screening_id, "classification_result", user, guest_hash)


@router.get("/{screening_id}/agents/explainability")
async def get_agent_explainability(
    screening_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User | None, Depends(get_current_user_optional)] = None,
    guest_hash: Annotated[str | None, Depends(get_guest_token_hash)] = None,
):
    return await _get_agent_state_slot(db, screening_id, "explainability_result", user, guest_hash)


@router.get("/{screening_id}/agents/knowledge")
async def get_agent_knowledge(
    screening_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User | None, Depends(get_current_user_optional)] = None,
    guest_hash: Annotated[str | None, Depends(get_guest_token_hash)] = None,
):
    return await _get_agent_state_slot(db, screening_id, "knowledge_result", user, guest_hash)


@router.get("/{screening_id}/agents/guidance")
async def get_agent_guidance(
    screening_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User | None, Depends(get_current_user_optional)] = None,
    guest_hash: Annotated[str | None, Depends(get_guest_token_hash)] = None,
):
    return await _get_agent_state_slot(db, screening_id, "screening_guidance_result", user, guest_hash)


@router.get("/{screening_id}/agents/report")
async def get_agent_report(
    screening_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User | None, Depends(get_current_user_optional)] = None,
    guest_hash: Annotated[str | None, Depends(get_guest_token_hash)] = None,
):
    return await _get_agent_state_slot(db, screening_id, "report_result", user, guest_hash)


@router.get("/{screening_id}/report/json")
async def download_json_report(
    screening_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User | None, Depends(get_current_user_optional)] = None,
    guest_hash: Annotated[str | None, Depends(get_guest_token_hash)] = None,
):
    rep = await _get_agent_state_slot(db, screening_id, "report_result", user, guest_hash)
    json_ref = rep.get("json_reference")
    if not json_ref:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="JSON report not generated.")
    raw = storage_service.get_bytes(json_ref)
    return Response(
        content=raw,
        media_type="application/json",
        headers={
            "Content-Disposition": f'attachment; filename="NailScan-AI-Report-{screening_id[:8]}.json"',
            "Cache-Control": "private, no-store",
        },
    )
