from __future__ import annotations

import asyncio
import time
import uuid
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.agents.classification.agent import classification_agent
from app.agents.classification.schemas import ClassificationInput
from app.agents.core.base_agent import BaseAgent
from app.agents.core.context import AgentContext
from app.agents.core.contracts import (
    AgentEventType,
    AgentExecutionStatus,
    AgentResult,
    SymptomQuestionnaire,
    WorkflowStatus,
)
from app.agents.core.events import agent_event_bus
from app.agents.core.registry import agent_registry
from app.agents.core.state import ScreeningState
from app.agents.explainability.agent import explainability_agent
from app.agents.explainability.schemas import ExplainabilityInput
from app.agents.image_quality.agent import image_quality_agent
from app.agents.image_quality.schemas import ImageQualityInput
from app.agents.knowledge.agent import knowledge_agent
from app.agents.knowledge.schemas import KnowledgeInput
from app.agents.report.agent import report_agent
from app.agents.report.schemas import ReportInput
from app.agents.screening.agent import screening_agent
from app.agents.screening.schemas import ScreeningInput
from app.database.base import AsyncSessionLocal
from app.database.models import (
    AgentDefinition,
    AgentExecution,
    AgentWorkflowRun,
    ExplainabilityResult,
    QualityAssessment,
    Screening,
    ScreeningGuidanceRecord,
    ScreeningPrediction,
    User,
    WorkflowCheckpoint,
)
from app.modules.inference.engine import inference_engine

WORKFLOW_VERSION = "2.0.0"
_CANCELLED_RUNS: set[str] = set()


class OrchestratorInput(BaseModel):
    screening_id: str
    symptoms: SymptomQuestionnaire | None = None
    generate_gradcam: bool = True
    generate_report: bool = True
    resume_run_id: str | None = None


class OrchestratorOutput(BaseModel):
    workflow_run_id: str
    screening_id: str
    trace_id: str
    workflow_status: WorkflowStatus
    completed_agents: list[str]
    skipped_agents: list[str]
    failed_agents: list[str]
    duration_ms: int
    warnings: list[str]


class MasterOrchestrationAgent(BaseAgent[OrchestratorInput, OrchestratorOutput]):
    agent_id = "A07"
    agent_key = "orchestrator"
    agent_name = "Master Orchestration Agent"
    agent_version = WORKFLOW_VERSION
    description = (
        "Coordinates A01–A06 through a typed directed execution graph with conditional quality "
        "and uncertainty gates, parallel Explainability + Knowledge execution, persistent checkpoints, "
        "interruption recovery, and sequenced SSE observability."
    )
    dependencies = ["A01", "A02", "A03", "A04", "A05", "A06"]
    tools = [
        "directed_graph_router",
        "parallel_task_dispatcher",
        "checkpoint_persister",
        "sequenced_event_emitter",
    ]
    capabilities = [
        "conditional_routing",
        "parallel_execution",
        "checkpoint_recovery",
        "failure_isolation",
    ]
    input_schema = OrchestratorInput
    output_schema = OrchestratorOutput

    def request_cancel(self, workflow_run_id: str) -> None:
        _CANCELLED_RUNS.add(workflow_run_id)

    async def _save_checkpoint(
        self,
        db: AsyncSession,
        state: ScreeningState,
        version: int,
    ) -> None:
        cp = WorkflowCheckpoint(
            workflow_run_id=state.workflow_run_id,
            checkpoint_version=version,
            state_reference=state.model_dump(mode="json"),
            completed_nodes=list(state.completed_agents),
        )
        db.add(cp)
        await db.flush()

    async def _persist_execution(
        self,
        db: AsyncSession,
        *,
        workflow_run_id: str,
        agent: BaseAgent[Any, Any],
        input_ref: dict[str, Any],
        result: AgentResult[Any],
        agent_def_ids: dict[str, str],
    ) -> AgentExecution:
        rec = AgentExecution(
            id=result.execution_id,
            workflow_run_id=workflow_run_id,
            agent_definition_id=agent_def_ids.get(agent.agent_key),
            agent_key=agent.agent_key,
            agent_name=agent.agent_name,
            agent_version=agent.agent_version,
            status=result.status.value,
            input_reference=input_ref,
            output_reference=result.output.model_dump(mode="json") if result.output else None,
            evidence_references=result.evidence_references,
            warnings=result.warnings,
            errors=result.errors,
            started_at=result.started_at,
            completed_at=result.completed_at,
            duration_ms=result.duration_ms,
            retry_count=result.retry_count,
            error_code=result.error_code,
        )
        db.add(rec)
        await db.flush()
        return rec

    async def _record_skipped(
        self,
        db: AsyncSession,
        *,
        state: ScreeningState,
        agent: BaseAgent[Any, Any],
        reason: str,
        agent_def_ids: dict[str, str],
    ) -> None:
        now = datetime.now(UTC)
        exec_id = str(uuid.uuid4())
        rec = AgentExecution(
            id=exec_id,
            workflow_run_id=state.workflow_run_id,
            agent_definition_id=agent_def_ids.get(agent.agent_key),
            agent_key=agent.agent_key,
            agent_name=agent.agent_name,
            agent_version=agent.agent_version,
            status=AgentExecutionStatus.SKIPPED.value,
            warnings=[reason],
            started_at=now,
            completed_at=now,
            duration_ms=0,
        )
        db.add(rec)
        await db.flush()
        state.record_agent_result(
            agent.agent_id,
            {
                "agent_id": agent.agent_id,
                "agent_name": agent.agent_name,
                "status": "SKIPPED",
                "duration_ms": 0,
                "reason": reason,
            },
            "SKIPPED",
        )
        await agent_event_bus.emit(
            db,
            screening_id=state.screening_id,
            workflow_run_id=state.workflow_run_id,
            trace_id=state.trace_id,
            agent_id=agent.agent_id,
            agent_name=agent.agent_name,
            event_type=AgentEventType.AGENT_SKIPPED,
            status="SKIPPED",
            message=reason,
            agent_execution_id=exec_id,
            duration_ms=0,
        )

    async def run_workflow(
        self,
        *,
        screening_id: str,
        symptoms: SymptomQuestionnaire | None = None,
        generate_gradcam: bool = True,
        generate_report: bool = True,
        idempotency_key: str | None = None,
        resume_run_id: str | None = None,
    ) -> ScreeningState:
        t_start = time.perf_counter()
        trace_id = uuid.uuid4().hex[:24]
        cp_version = 0

        async with AsyncSessionLocal() as db:
            # Load agent definition IDs
            defs = (await db.execute(select(AgentDefinition))).scalars().all()
            agent_def_ids = {d.agent_key: d.id for d in defs}

            # Load screening record with relations
            s_stmt = (
                select(Screening)
                .options(
                    selectinload(Screening.images),
                    selectinload(Screening.predictions),
                    selectinload(Screening.quality_assessment),
                    selectinload(Screening.explanation),
                )
                .where(Screening.id == screening_id)
            )
            screening = (await db.execute(s_stmt)).scalar_one_or_none()
            if screening is None:
                raise ValueError(f"Screening '{screening_id}' not found.")

            user_display_name: str | None = None
            if screening.owner_id:
                u = (await db.execute(select(User).where(User.id == screening.owner_id))).scalar_one_or_none()
                if u:
                    user_display_name = u.display_name

            orig_img = next((i for i in screening.images if i.image_type == "original"), None)

            # Checkpoint recovery if resume_run_id is provided
            state: ScreeningState | None = None
            wf_run: AgentWorkflowRun | None = None
            if resume_run_id:
                wf_run = (
                    await db.execute(select(AgentWorkflowRun).where(AgentWorkflowRun.id == resume_run_id))
                ).scalar_one_or_none()
                if wf_run:
                    last_cp = (
                        await db.execute(
                            select(WorkflowCheckpoint)
                            .where(WorkflowCheckpoint.workflow_run_id == wf_run.id)
                            .order_by(desc(WorkflowCheckpoint.checkpoint_version))
                            .limit(1)
                        )
                    ).scalar_one_or_none()
                    if last_cp and last_cp.state_reference:
                        state = ScreeningState.model_validate(last_cp.state_reference)
                        cp_version = last_cp.checkpoint_version
                        wf_run.retry_count += 1
                        wf_run.status = WorkflowStatus.RUNNING.value
                        trace_id = wf_run.trace_id
                        # Reset sequence counter to continue cleanly after previous events
                        agent_event_bus.reset_sequence(wf_run.id, start=50 * wf_run.retry_count)

            if wf_run is None or state is None:
                wf_run = AgentWorkflowRun(
                    screening_id=screening.id,
                    workflow_version=WORKFLOW_VERSION,
                    idempotency_key=idempotency_key,
                    status=WorkflowStatus.RUNNING.value,
                    trace_id=trace_id,
                    input_payload={
                        "symptoms": symptoms.model_dump() if symptoms else None,
                        "generate_gradcam": generate_gradcam,
                        "generate_report": generate_report,
                    },
                )
                db.add(wf_run)
                await db.flush()
                agent_event_bus.reset_sequence(wf_run.id, start=0)

                state = ScreeningState(
                    screening_id=screening.id,
                    workflow_run_id=wf_run.id,
                    user_id=screening.owner_id,
                    trace_id=trace_id,
                    workflow_version=WORKFLOW_VERSION,
                    model_version=inference_engine.model_version or None,
                    image_reference=orig_img.storage_key if orig_img else None,
                    image_checksum=orig_img.checksum if orig_img else None,
                    user_consent=bool(screening.consent_reference),
                    body_site=screening.body_site,
                    user_notes=screening.user_notes,
                    symptom_questionnaire=symptoms,
                    pending_agents=["A01", "A02", "A03", "A04", "A05", "A06"],
                    workflow_status=WorkflowStatus.RUNNING,
                )

            _CANCELLED_RUNS.discard(wf_run.id)
            ctx = AgentContext(
                screening_id=screening.id,
                workflow_run_id=wf_run.id,
                trace_id=trace_id,
                user_id=screening.owner_id,
                workflow_version=WORKFLOW_VERSION,
                model_version=inference_engine.model_version or None,
            )

            await agent_event_bus.emit(
                db,
                screening_id=screening.id,
                workflow_run_id=wf_run.id,
                trace_id=trace_id,
                agent_id=self.agent_id,
                agent_name=self.agent_name,
                event_type=AgentEventType.WORKFLOW_STARTED,
                status="RUNNING",
                message="Master Orchestration Agent initialized multi-agent screening workflow.",
                legacy_stage="VALIDATING",
            )
            cp_version += 1
            await self._save_checkpoint(db, state, cp_version)
            await db.commit()

            try:
                # -----------------------------------------------------------------
                # NODE 1: A01 — IMAGE QUALITY AGENT
                # -----------------------------------------------------------------
                if "A01" not in state.completed_agents:
                    if wf_run.id in _CANCELLED_RUNS:
                        return await self._finalize_cancelled(db, screening, wf_run, state, t_start)

                    if orig_img is None:
                        # No accepted image (e.g., previously rejected during upload)
                        q_status = screening.image_quality_status or "REJECTED"
                        state.set_agent_output(
                            "A01",
                            screening.quality_assessment.assessment_details
                            if screening.quality_assessment
                            else {"quality_status": q_status, "retake_instructions": ["Please upload a valid nail photo."]},
                        )
                        state.record_agent_result(
                            "A01",
                            {"agent_id": "A01", "agent_name": image_quality_agent.agent_name, "status": "SUCCEEDED", "duration_ms": 0},
                            "SUCCEEDED",
                        )
                    else:
                        await agent_event_bus.emit(
                            db,
                            screening_id=screening.id,
                            workflow_run_id=wf_run.id,
                            trace_id=trace_id,
                            agent_id="A01",
                            agent_name=image_quality_agent.agent_name,
                            event_type=AgentEventType.AGENT_STARTED,
                            status="RUNNING",
                            message="Checking image quality (sharpness, illumination, contrast, dimensions).",
                            legacy_stage="QUALITY_CHECK",
                        )
                        await db.commit()

                        q_in = ImageQualityInput(
                            screening_id=screening.id,
                            image_reference=orig_img.storage_key,
                            image_checksum=orig_img.checksum,
                        )
                        q_res = await image_quality_agent.run(q_in, ctx)
                        await self._persist_execution(
                            db,
                            workflow_run_id=wf_run.id,
                            agent=image_quality_agent,
                            input_ref=q_in.model_dump(),
                            result=q_res,
                            agent_def_ids=agent_def_ids,
                        )
                        q_out_dict = q_res.output.model_dump(mode="json") if q_res.output else None
                        state.set_agent_output("A01", q_out_dict)
                        state.record_agent_result(
                            "A01",
                            {
                                "agent_id": "A01",
                                "agent_name": image_quality_agent.agent_name,
                                "status": q_res.status.value,
                                "duration_ms": q_res.duration_ms,
                                "quality_status": q_res.output.quality_status if q_res.output else "REJECTED",
                            },
                            q_res.status.value,
                        )
                        if q_res.output:
                            screening.image_quality_status = q_res.output.quality_status
                            if screening.quality_assessment:
                                screening.quality_assessment.assessment_status = q_res.output.quality_status
                                screening.quality_assessment.assessment_details = q_out_dict or {}
                            else:
                                db.add(
                                    QualityAssessment(
                                        screening_id=screening.id,
                                        engine_version=q_res.output.quality_engine_version,
                                        assessment_status=q_res.output.quality_status,
                                        assessment_details=q_out_dict or {},
                                    )
                                )
                        await agent_event_bus.emit(
                            db,
                            screening_id=screening.id,
                            workflow_run_id=wf_run.id,
                            trace_id=trace_id,
                            agent_id="A01",
                            agent_name=image_quality_agent.agent_name,
                            event_type=AgentEventType.AGENT_COMPLETED
                            if q_res.status == AgentExecutionStatus.SUCCEEDED
                            else AgentEventType.AGENT_FAILED,
                            status=q_res.status.value,
                            message=(
                                f"Image quality: {q_res.output.quality_status}"
                                if q_res.output
                                else "Image quality check failed."
                            ),
                            agent_execution_id=q_res.execution_id,
                            duration_ms=q_res.duration_ms,
                            public_metadata={"quality_status": q_res.output.quality_status if q_res.output else None},
                        )
                    cp_version += 1
                    await self._save_checkpoint(db, state, cp_version)
                    await db.commit()

                quality_status = (state.quality_result or {}).get("quality_status") or (
                    state.quality_result or {}
                ).get("status") or "REJECTED"

                # -----------------------------------------------------------------
                # CONDITIONAL QUALITY GATE
                # -----------------------------------------------------------------
                if quality_status == "REJECTED":
                    screening.outcome = "IMAGE_QUALITY_REJECTED"
                    state.warnings.append("Image rejected by quality gate; classification and Grad-CAM skipped.")
                    await self._record_skipped(
                        db, state=state, agent=classification_agent,
                        reason="Skipped because image did not pass quality gate.", agent_def_ids=agent_def_ids
                    )
                    await self._record_skipped(
                        db, state=state, agent=explainability_agent,
                        reason="Skipped because image did not pass quality gate.", agent_def_ids=agent_def_ids
                    )
                    await self._record_skipped(
                        db, state=state, agent=knowledge_agent,
                        reason="Skipped because no classification was performed on rejected image.", agent_def_ids=agent_def_ids
                    )
                    await db.commit()
                else:
                    # -------------------------------------------------------------
                    # NODE 2: A02 — CLASSIFICATION AGENT
                    # -------------------------------------------------------------
                    if "A02" not in state.completed_agents:
                        if wf_run.id in _CANCELLED_RUNS:
                            return await self._finalize_cancelled(db, screening, wf_run, state, t_start)

                        screening.status = "INFERENCE"
                        await agent_event_bus.emit(
                            db,
                            screening_id=screening.id,
                            workflow_run_id=wf_run.id,
                            trace_id=trace_id,
                            agent_id="A02",
                            agent_name=classification_agent.agent_name,
                            event_type=AgentEventType.AGENT_STARTED,
                            status="RUNNING",
                            message="Analyzing nail photograph with calibrated DenseNet-201 classifier.",
                            legacy_stage="INFERENCE",
                        )
                        await db.commit()

                        c_in = ClassificationInput(
                            screening_id=screening.id,
                            image_reference=state.image_reference or "",
                            quality_status=quality_status,  # type: ignore[arg-type]
                        )
                        c_res = await classification_agent.run(c_in, ctx)
                        await self._persist_execution(
                            db,
                            workflow_run_id=wf_run.id,
                            agent=classification_agent,
                            input_ref=c_in.model_dump(),
                            result=c_res,
                            agent_def_ids=agent_def_ids,
                        )
                        c_out_dict = c_res.output.model_dump(mode="json") if c_res.output else None
                        state.set_agent_output("A02", c_out_dict)
                        state.record_agent_result(
                            "A02",
                            {
                                "agent_id": "A02",
                                "agent_name": classification_agent.agent_name,
                                "status": c_res.status.value,
                                "duration_ms": c_res.duration_ms,
                                "prediction_status": c_res.output.prediction_status if c_res.output else "FAILED",
                                "predicted_class": c_res.output.predicted_class_label if c_res.output else None,
                            },
                            c_res.status.value,
                        )

                        if c_res.output and c_res.output.prediction_status in (
                            "PREDICTION_AVAILABLE",
                            "UNCERTAIN_PREDICTION",
                        ):
                            for old_p in list(screening.predictions):
                                await db.delete(old_p)
                            await db.flush()
                            for p in c_res.output.alternative_predictions:
                                db.add(
                                    ScreeningPrediction(
                                        screening_id=screening.id,
                                        class_index=p.class_index,
                                        class_label=p.class_label,
                                        probability=p.probability,
                                        ranking=p.ranking,
                                    )
                                )
                            screening.outcome = c_res.output.prediction_status
                            screening.predicted_class = c_res.output.predicted_class_label
                            screening.calibrated_confidence = c_res.output.calibrated_confidence
                            screening.inference_duration_ms = c_res.output.inference_duration_ms
                            state.model_version = c_res.output.model_version

                        await agent_event_bus.emit(
                            db,
                            screening_id=screening.id,
                            workflow_run_id=wf_run.id,
                            trace_id=trace_id,
                            agent_id="A02",
                            agent_name=classification_agent.agent_name,
                            event_type=AgentEventType.AGENT_COMPLETED
                            if c_res.status == AgentExecutionStatus.SUCCEEDED
                            else AgentEventType.AGENT_FAILED,
                            status=c_res.status.value,
                            message=(
                                f"Prediction generated: {c_res.output.predicted_class_label} "
                                f"({(c_res.output.calibrated_confidence or 0)*100:.1f}%)"
                                if c_res.output and c_res.output.predicted_class_label
                                else "Classification did not return a prediction."
                            ),
                            agent_execution_id=c_res.execution_id,
                            duration_ms=c_res.duration_ms,
                            public_metadata={
                                "prediction_status": c_res.output.prediction_status if c_res.output else None,
                                "predicted_class": c_res.output.predicted_class_label if c_res.output else None,
                            },
                            legacy_stage="CALIBRATING",
                        )
                        cp_version += 1
                        await self._save_checkpoint(db, state, cp_version)
                        await db.commit()

                    # -------------------------------------------------------------
                    # CONDITIONAL UNCERTAINTY GATE + PARALLEL A03 || A04
                    # -------------------------------------------------------------
                    cls_out = state.classification_result or {}
                    pred_status = cls_out.get("prediction_status")
                    pred_label = cls_out.get("predicted_class_label")
                    pred_idx = cls_out.get("predicted_class_id")

                    if pred_status not in ("PREDICTION_AVAILABLE", "UNCERTAIN_PREDICTION"):
                        state.warnings.append("Classification unavailable; Explainability and Knowledge skipped.")
                        await self._record_skipped(
                            db, state=state, agent=explainability_agent,
                            reason="Skipped because classification was unavailable.", agent_def_ids=agent_def_ids
                        )
                        await self._record_skipped(
                            db, state=state, agent=knowledge_agent,
                            reason="Skipped because classification was unavailable.", agent_def_ids=agent_def_ids
                        )
                        await db.commit()
                    else:
                        if wf_run.id in _CANCELLED_RUNS:
                            return await self._finalize_cancelled(db, screening, wf_run, state, t_start)

                        run_a03 = generate_gradcam and ("A03" not in state.completed_agents)
                        run_a04 = "A04" not in state.completed_agents

                        if run_a03:
                            await agent_event_bus.emit(
                                db,
                                screening_id=screening.id,
                                workflow_run_id=wf_run.id,
                                trace_id=trace_id,
                                agent_id="A03",
                                agent_name=explainability_agent.agent_name,
                                event_type=AgentEventType.AGENT_STARTED,
                                status="RUNNING",
                                message="Generating Grad-CAM visual explanation.",
                                legacy_stage="EXPLAINABILITY",
                            )
                        elif not generate_gradcam:
                            await self._record_skipped(
                                db, state=state, agent=explainability_agent,
                                reason="Grad-CAM generation disabled for this run.", agent_def_ids=agent_def_ids
                            )

                        if run_a04:
                            await agent_event_bus.emit(
                                db,
                                screening_id=screening.id,
                                workflow_run_id=wf_run.id,
                                trace_id=trace_id,
                                agent_id="A04",
                                agent_name=knowledge_agent.agent_name,
                                event_type=AgentEventType.AGENT_STARTED,
                                status="RUNNING",
                                message="Retrieving verified condition information and references.",
                            )
                        await db.commit()

                        # Parallel dispatch of independent agents A03 || A04
                        tasks: list[Any] = []
                        task_keys: list[str] = []
                        if run_a03:
                            e_in = ExplainabilityInput(
                                screening_id=screening.id,
                                image_reference=state.image_reference or "",
                                target_class_index=int(pred_idx or 0),
                                target_class_label=str(pred_label or ""),
                                prediction_status=str(pred_status),
                            )
                            tasks.append(explainability_agent.run(e_in, ctx))
                            task_keys.append("A03")
                        if run_a04:
                            # Least privilege: KnowledgeAgent receives ONLY class label & status (never raw image!)
                            k_in = KnowledgeInput(
                                screening_id=screening.id,
                                predicted_class_label=pred_label,
                                prediction_status=str(pred_status),
                            )
                            tasks.append(knowledge_agent.run(k_in, ctx))
                            task_keys.append("A04")

                        parallel_results = await asyncio.gather(*tasks) if tasks else []
                        res_map = dict(zip(task_keys, parallel_results, strict=False))

                        # Merge A03 state (error-isolated so classification is preserved!)
                        if "A03" in res_map:
                            e_res = res_map["A03"]
                            await self._persist_execution(
                                db,
                                workflow_run_id=wf_run.id,
                                agent=explainability_agent,
                                input_ref={"target_class": pred_label},
                                result=e_res,
                                agent_def_ids=agent_def_ids,
                            )
                            e_dict = e_res.output.model_dump(mode="json") if e_res.output else None
                            state.set_agent_output("A03", e_dict)
                            state.record_agent_result(
                                "A03",
                                {
                                    "agent_id": "A03",
                                    "agent_name": explainability_agent.agent_name,
                                    "status": e_res.status.value,
                                    "duration_ms": e_res.duration_ms,
                                    "explanation_status": e_res.output.explanation_status if e_res.output else "UNAVAILABLE",
                                },
                                e_res.status.value,
                            )
                            if screening.explanation:
                                await db.delete(screening.explanation)
                                await db.flush()
                            if e_res.output and e_res.output.explanation_status == "AVAILABLE":
                                db.add(
                                    ExplainabilityResult(
                                        screening_id=screening.id,
                                        method=e_res.output.explanation_method,
                                        target_class=e_res.output.target_class,
                                        target_layer=e_res.output.target_layer or "features.norm5",
                                        heatmap_storage_key=e_res.output.heatmap_reference,
                                        overlay_storage_key=e_res.output.overlay_reference,
                                        status="COMPLETED",
                                        duration_ms=e_res.output.generation_duration_ms,
                                    )
                                )
                            else:
                                state.warnings.append("Grad-CAM visual explanation unavailable; classification preserved.")
                                db.add(
                                    ExplainabilityResult(
                                        screening_id=screening.id,
                                        method="gradcam",
                                        target_class=str(pred_label or ""),
                                        target_layer="unavailable",
                                        status="FAILED",
                                        error_message="; ".join(e_res.errors) or "Explanation unavailable.",
                                    )
                                )
                            await agent_event_bus.emit(
                                db,
                                screening_id=screening.id,
                                workflow_run_id=wf_run.id,
                                trace_id=trace_id,
                                agent_id="A03",
                                agent_name=explainability_agent.agent_name,
                                event_type=AgentEventType.AGENT_COMPLETED
                                if e_res.status == AgentExecutionStatus.SUCCEEDED
                                else AgentEventType.AGENT_FAILED,
                                status=e_res.status.value,
                                message=(
                                    "Explanation available (Grad-CAM unpadded to original image)."
                                    if e_res.output and e_res.output.explanation_status == "AVAILABLE"
                                    else "Explanation unavailable; classification preserved."
                                ),
                                agent_execution_id=e_res.execution_id,
                                duration_ms=e_res.duration_ms,
                            )

                        # Merge A04 state (error-isolated)
                        if "A04" in res_map:
                            k_res = res_map["A04"]
                            await self._persist_execution(
                                db,
                                workflow_run_id=wf_run.id,
                                agent=knowledge_agent,
                                input_ref={"predicted_class_label": pred_label, "prediction_status": pred_status},
                                result=k_res,
                                agent_def_ids=agent_def_ids,
                            )
                            k_dict = k_res.output.model_dump(mode="json") if k_res.output else None
                            state.set_agent_output("A04", k_dict)
                            state.record_agent_result(
                                "A04",
                                {
                                    "agent_id": "A04",
                                    "agent_name": knowledge_agent.agent_name,
                                    "status": k_res.status.value,
                                    "duration_ms": k_res.duration_ms,
                                    "knowledge_status": k_res.output.knowledge_status if k_res.output else "KNOWLEDGE_UNAVAILABLE",
                                },
                                k_res.status.value,
                            )
                            if k_res.warnings:
                                state.warnings.extend(k_res.warnings)
                            await agent_event_bus.emit(
                                db,
                                screening_id=screening.id,
                                workflow_run_id=wf_run.id,
                                trace_id=trace_id,
                                agent_id="A04",
                                agent_name=knowledge_agent.agent_name,
                                event_type=AgentEventType.AGENT_COMPLETED
                                if k_res.status == AgentExecutionStatus.SUCCEEDED
                                else AgentEventType.AGENT_FAILED,
                                status=k_res.status.value,
                                message=(
                                    f"Verified condition information retrieved ({len(k_res.output.citations)} citations)."
                                    if k_res.output and k_res.output.knowledge_status == "AVAILABLE"
                                    else "Verified educational information unavailable or suppressed."
                                ),
                                agent_execution_id=k_res.execution_id,
                                duration_ms=k_res.duration_ms,
                            )

                        cp_version += 1
                        await self._save_checkpoint(db, state, cp_version)
                        await db.commit()

                # -----------------------------------------------------------------
                # NODE 4: A05 — SCREENING AGENT (ALWAYS RUNS FOR SYMPTOM SAFETY!)
                # -----------------------------------------------------------------
                if "A05" not in state.completed_agents:
                    if wf_run.id in _CANCELLED_RUNS:
                        return await self._finalize_cancelled(db, screening, wf_run, state, t_start)

                    await agent_event_bus.emit(
                        db,
                        screening_id=screening.id,
                        workflow_run_id=wf_run.id,
                        trace_id=trace_id,
                        agent_id="A05",
                        agent_name=screening_agent.agent_name,
                        event_type=AgentEventType.AGENT_STARTED,
                        status="RUNNING",
                        message="Evaluating screening evidence and symptom safety rules.",
                    )
                    await db.commit()

                    cls_out = state.classification_result or {}
                    kn_out = state.knowledge_result or {}
                    s_in = ScreeningInput(
                        screening_id=screening.id,
                        quality_status=quality_status,  # type: ignore[arg-type]
                        prediction_status=cls_out.get("prediction_status"),
                        predicted_class_label=cls_out.get("predicted_class_label"),
                        calibrated_confidence=cls_out.get("calibrated_confidence"),
                        knowledge_status=kn_out.get("knowledge_status"),
                        symptoms=state.symptom_questionnaire,
                    )
                    s_res = await screening_agent.run(s_in, ctx)
                    await self._persist_execution(
                        db,
                        workflow_run_id=wf_run.id,
                        agent=screening_agent,
                        input_ref=s_in.model_dump(mode="json"),
                        result=s_res,
                        agent_def_ids=agent_def_ids,
                    )
                    s_dict = s_res.output.model_dump(mode="json") if s_res.output else None
                    state.set_agent_output("A05", s_dict)
                    state.record_agent_result(
                        "A05",
                        {
                            "agent_id": "A05",
                            "agent_name": screening_agent.agent_name,
                            "status": s_res.status.value,
                            "duration_ms": s_res.duration_ms,
                            "attention_category": s_res.output.attention_category if s_res.output else None,
                        },
                        s_res.status.value,
                    )
                    if s_res.output:
                        db.add(
                            ScreeningGuidanceRecord(
                                screening_id=screening.id,
                                rule_version=s_res.output.screening_rule_version,
                                outcome=s_res.output.attention_category,
                                guidance=s_dict or {},
                                evidence_references=s_res.output.evidence_references,
                            )
                        )
                    await agent_event_bus.emit(
                        db,
                        screening_id=screening.id,
                        workflow_run_id=wf_run.id,
                        trace_id=trace_id,
                        agent_id="A05",
                        agent_name=screening_agent.agent_name,
                        event_type=AgentEventType.AGENT_COMPLETED
                        if s_res.status == AgentExecutionStatus.SUCCEEDED
                        else AgentEventType.AGENT_FAILED,
                        status=s_res.status.value,
                        message=(
                            f"Consultation guidance available ({s_res.output.attention_category.replace('_', ' ')})."
                            if s_res.output
                            else "Screening guidance unavailable."
                        ),
                        agent_execution_id=s_res.execution_id,
                        duration_ms=s_res.duration_ms,
                    )
                    cp_version += 1
                    await self._save_checkpoint(db, state, cp_version)
                    await db.commit()

                # -----------------------------------------------------------------
                # NODE 5: A06 — REPORT AGENT
                # -----------------------------------------------------------------
                if generate_report and "A06" not in state.completed_agents:
                    if wf_run.id in _CANCELLED_RUNS:
                        return await self._finalize_cancelled(db, screening, wf_run, state, t_start)

                    await agent_event_bus.emit(
                        db,
                        screening_id=screening.id,
                        workflow_run_id=wf_run.id,
                        trace_id=trace_id,
                        agent_id="A06",
                        agent_name=report_agent.agent_name,
                        event_type=AgentEventType.AGENT_STARTED,
                        status="RUNNING",
                        message="Consolidating multi-agent outputs into PDF and JSON reports.",
                        legacy_stage="REPORT_GENERATION",
                    )
                    await db.commit()

                    r_in = ReportInput(
                        screening_id=screening.id,
                        workflow_run_id=wf_run.id,
                        trace_id=trace_id,
                        user_display_name=user_display_name,
                        body_site=screening.body_site,
                        image_reference=state.image_reference,
                        quality_result=state.quality_result,
                        classification_result=state.classification_result,
                        explainability_result=state.explainability_result,
                        knowledge_result=state.knowledge_result,
                        screening_guidance_result=state.screening_guidance_result,
                        agent_execution_records=state.agent_execution_records,
                    )
                    r_res = await report_agent.run(r_in, ctx)
                    await self._persist_execution(
                        db,
                        workflow_run_id=wf_run.id,
                        agent=report_agent,
                        input_ref={"screening_id": screening.id},
                        result=r_res,
                        agent_def_ids=agent_def_ids,
                    )
                    r_dict = r_res.output.model_dump(mode="json") if r_res.output else None
                    state.set_agent_output("A06", r_dict)
                    state.record_agent_result(
                        "A06",
                        {
                            "agent_id": "A06",
                            "agent_name": report_agent.agent_name,
                            "status": r_res.status.value,
                            "duration_ms": r_res.duration_ms,
                            "report_status": r_res.output.report_status if r_res.output else "FAILED",
                        },
                        r_res.status.value,
                    )
                    if r_res.status != AgentExecutionStatus.SUCCEEDED:
                        state.warnings.append("Report generation failed; screening results preserved.")
                    await agent_event_bus.emit(
                        db,
                        screening_id=screening.id,
                        workflow_run_id=wf_run.id,
                        trace_id=trace_id,
                        agent_id="A06",
                        agent_name=report_agent.agent_name,
                        event_type=AgentEventType.AGENT_COMPLETED
                        if r_res.status == AgentExecutionStatus.SUCCEEDED
                        else AgentEventType.AGENT_FAILED,
                        status=r_res.status.value,
                        message=(
                            f"Screening report ready ({r_res.output.report_status})."
                            if r_res.output
                            else "Report generation failed."
                        ),
                        agent_execution_id=r_res.execution_id,
                        duration_ms=r_res.duration_ms,
                    )
                    cp_version += 1
                    await self._save_checkpoint(db, state, cp_version)
                    await db.commit()

                # -----------------------------------------------------------------
                # FINALIZE WORKFLOW STATUS
                # -----------------------------------------------------------------
                total_ms = max(1, int((time.perf_counter() - t_start) * 1000))
                if quality_status == "REJECTED":
                    final_wf = WorkflowStatus.REJECTED
                    screening.status = "COMPLETED"
                elif state.failed_agents or state.warnings:
                    final_wf = WorkflowStatus.COMPLETED_WITH_WARNINGS
                    screening.status = "COMPLETED"
                else:
                    final_wf = WorkflowStatus.COMPLETED
                    screening.status = "COMPLETED"

                now = datetime.now(UTC)
                state.workflow_status = final_wf
                state.completed_at = now
                screening.completed_at = now
                wf_run.status = final_wf.value
                wf_run.completed_at = now
                wf_run.duration_ms = total_ms
                wf_run.summary_payload = {
                    "completed_agents": state.completed_agents,
                    "skipped_agents": state.skipped_agents,
                    "failed_agents": state.failed_agents,
                    "warnings": state.warnings,
                }

                term_event = (
                    AgentEventType.WORKFLOW_COMPLETED_WITH_WARNINGS
                    if final_wf == WorkflowStatus.COMPLETED_WITH_WARNINGS
                    else AgentEventType.WORKFLOW_COMPLETED
                )
                await agent_event_bus.emit(
                    db,
                    screening_id=screening.id,
                    workflow_run_id=wf_run.id,
                    trace_id=trace_id,
                    agent_id=self.agent_id,
                    agent_name=self.agent_name,
                    event_type=term_event,
                    status=final_wf.value,
                    message=f"Multi-agent workflow finished with status {final_wf.value}.",
                    duration_ms=total_ms,
                    public_metadata=wf_run.summary_payload,
                    legacy_stage="COMPLETED",
                )
                cp_version += 1
                await self._save_checkpoint(db, state, cp_version)
                await db.commit()
                return state

            except Exception as exc:
                total_ms = max(1, int((time.perf_counter() - t_start) * 1000))
                now = datetime.now(UTC)
                state.workflow_status = WorkflowStatus.FAILED
                state.completed_at = now
                screening.status = "FAILED"
                screening.outcome = "ANALYSIS_FAILED"
                screening.error_message = str(exc)
                wf_run.status = WorkflowStatus.FAILED.value
                wf_run.completed_at = now
                wf_run.duration_ms = total_ms
                await agent_event_bus.emit(
                    db,
                    screening_id=screening.id,
                    workflow_run_id=wf_run.id,
                    trace_id=trace_id,
                    agent_id=self.agent_id,
                    agent_name=self.agent_name,
                    event_type=AgentEventType.WORKFLOW_FAILED,
                    status="FAILED",
                    message=f"Workflow failed: {exc}",
                    duration_ms=total_ms,
                    legacy_stage="FAILED",
                )
                await db.commit()
                return state

    async def _finalize_cancelled(
        self,
        db: AsyncSession,
        screening: Screening,
        wf_run: AgentWorkflowRun,
        state: ScreeningState,
        t_start: float,
    ) -> ScreeningState:
        total_ms = max(1, int((time.perf_counter() - t_start) * 1000))
        now = datetime.now(UTC)
        state.workflow_status = WorkflowStatus.CANCELLED
        state.completed_at = now
        screening.status = "CANCELLED"
        wf_run.status = WorkflowStatus.CANCELLED.value
        wf_run.completed_at = now
        wf_run.duration_ms = total_ms
        await agent_event_bus.emit(
            db,
            screening_id=screening.id,
            workflow_run_id=wf_run.id,
            trace_id=state.trace_id,
            agent_id=self.agent_id,
            agent_name=self.agent_name,
            event_type=AgentEventType.WORKFLOW_CANCELLED,
            status="CANCELLED",
            message="Workflow cancelled by user.",
            duration_ms=total_ms,
            legacy_stage="CANCELLED",
        )
        await db.commit()
        return state

    async def execute(
        self, payload: OrchestratorInput, ctx: AgentContext
    ) -> tuple[OrchestratorOutput, list[str], list[str]]:
        state = await self.run_workflow(
            screening_id=payload.screening_id,
            symptoms=payload.symptoms,
            generate_gradcam=payload.generate_gradcam,
            generate_report=payload.generate_report,
            resume_run_id=payload.resume_run_id,
        )
        dur = 0
        if state.completed_at and state.started_at:
            dur = max(1, int((state.completed_at - state.started_at).total_seconds() * 1000))
        return (
            OrchestratorOutput(
                workflow_run_id=state.workflow_run_id,
                screening_id=state.screening_id,
                trace_id=state.trace_id,
                workflow_status=state.workflow_status,
                completed_agents=state.completed_agents,
                skipped_agents=state.skipped_agents,
                failed_agents=state.failed_agents,
                duration_ms=dur,
                warnings=state.warnings,
            ),
            [f"workflow_run:{state.workflow_run_id}"],
            state.warnings,
        )


master_orchestrator = MasterOrchestrationAgent()


def bootstrap_agents() -> None:
    """Register all 7 explicitly implemented NailScan-AI agents."""
    for ag in (
        image_quality_agent,
        classification_agent,
        explainability_agent,
        knowledge_agent,
        screening_agent,
        report_agent,
        master_orchestrator,
    ):
        agent_registry.register(ag)


bootstrap_agents()
