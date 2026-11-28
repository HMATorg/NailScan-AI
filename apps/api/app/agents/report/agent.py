from __future__ import annotations

import asyncio
import json
import time
from datetime import UTC, datetime
from typing import Any

from app.agents.core.base_agent import BaseAgent
from app.agents.core.context import AgentContext
from app.agents.core.policies import REPORT_POLICY
from app.agents.report.schemas import ReportInput, ReportOutput
from app.database.base import AsyncSessionLocal
from app.database.models import Report
from app.modules.inference.engine import inference_engine
from app.modules.reports.generator import REPORT_VERSION, generate_screening_pdf
from app.modules.storage.service import storage_service


class ReportAgent(BaseAgent[ReportInput, ReportOutput]):
    agent_id = "A06"
    agent_key = "report"
    agent_name = "Report Agent"
    agent_version = "2.0.0"
    description = (
        "Consolidates verified outputs from A01–A05 into a machine-readable JSON report "
        "and a structured multi-agent PDF screening report without reinterpreting predictions."
    )
    dependencies = ["A01", "A02", "A03", "A04", "A05"]
    tools = ["structured_report_aggregator", "json_report_serializer", "reportlab_pdf_synthesizer"]
    capabilities = ["multi_agent_pdf_report", "json_report_export"]
    input_schema = ReportInput
    output_schema = ReportOutput
    policy = REPORT_POLICY

    async def execute(
        self, payload: ReportInput, ctx: AgentContext
    ) -> tuple[ReportOutput, list[str], list[str]]:
        t0 = time.perf_counter()
        included: list[str] = ["screening_identification", "agent_execution_summary"]
        unavailable: list[str] = []

        q = payload.quality_result
        c = payload.classification_result
        e = payload.explainability_result
        k = payload.knowledge_result
        g = payload.screening_guidance_result

        if q:
            included.append("image_quality_assessment")
        else:
            unavailable.append("image_quality_assessment")

        if c and c.get("prediction_status") in ("PREDICTION_AVAILABLE", "UNCERTAIN_PREDICTION"):
            included.append("ai_classification_result")
        else:
            unavailable.append("ai_classification_result")

        if e and e.get("explanation_status") == "AVAILABLE":
            included.append("explainability_visualizations")
        else:
            unavailable.append("explainability_visualizations")

        if k and k.get("knowledge_status") == "AVAILABLE":
            included.append("educational_condition_information")
            included.append("medical_references")
        else:
            unavailable.append("educational_condition_information")

        if g:
            included.append("professional_consultation_guidance")
        else:
            unavailable.append("professional_consultation_guidance")

        # 1. Machine-readable structured JSON report separating model, user, knowledge, and rule outputs
        json_report: dict[str, Any] = {
            "report_version": "2.0",
            "generated_at": datetime.now(UTC).isoformat(),
            "screening_id": payload.screening_id,
            "workflow_run_id": payload.workflow_run_id,
            "trace_id": payload.trace_id,
            "sections": {
                "image_quality": q,
                "model_classification": c,
                "explainability": e,
                "retrieved_educational_knowledge": k,
                "rule_based_screening_guidance": g,
            },
            "agent_execution_summary": payload.agent_execution_records,
            "included_sections": included,
            "unavailable_sections": unavailable,
        }
        json_bytes = json.dumps(json_report, indent=2, default=str).encode("utf-8")
        json_key = storage_service.generate_key("reports", "json")
        await asyncio.to_thread(storage_service.put_bytes, json_key, json_bytes, "application/json")

        # 2. Fetch authorized original & Grad-CAM overlay bytes if present
        orig_bytes = None
        if payload.image_reference:
            try:
                orig_bytes = await asyncio.to_thread(storage_service.get_bytes, payload.image_reference)
            except Exception:
                orig_bytes = None

        overlay_bytes = None
        if e and e.get("overlay_reference"):
            try:
                overlay_bytes = await asyncio.to_thread(storage_service.get_bytes, e["overlay_reference"])
            except Exception:
                overlay_bytes = None

        preds = (c or {}).get("alternative_predictions", [])
        pdf_bytes = await asyncio.to_thread(
            generate_screening_pdf,
            screening_id=payload.screening_id,
            created_at=datetime.now(UTC),
            outcome=(c or {}).get("prediction_status") or (q or {}).get("quality_status"),
            predicted_class=(c or {}).get("predicted_class_label"),
            calibrated_confidence=(c or {}).get("calibrated_confidence"),
            predictions=preds,
            quality_status=(q or {}).get("quality_status"),
            quality_details=q,
            model_architecture=(c or {}).get("model_architecture") or inference_engine.architecture or "unknown",
            model_version=(c or {}).get("model_version") or inference_engine.model_version or "unknown",
            inference_duration_ms=(c or {}).get("inference_duration_ms"),
            original_image_bytes=orig_bytes,
            overlay_image_bytes=overlay_bytes,
            user_display_name=payload.user_display_name,
            body_site=payload.body_site,
            knowledge_result=k,
            guidance_result=g,
            agent_summary=payload.agent_execution_records,
        )
        pdf_key = storage_service.generate_key("reports", "pdf")
        checksum = await asyncio.to_thread(storage_service.put_bytes, pdf_key, pdf_bytes, "application/pdf")

        async with AsyncSessionLocal() as db:
            rep = Report(
                screening_id=payload.screening_id,
                report_version=REPORT_VERSION,
                storage_key=pdf_key,
                checksum=checksum,
            )
            db.add(rep)
            await db.commit()
            await db.refresh(rep)
            report_id = rep.id

        duration_ms = max(1, int((time.perf_counter() - t0) * 1000))
        status_val = "PARTIAL" if unavailable else "READY"
        return (
            ReportOutput(
                report_status=status_val,  # type: ignore[arg-type]
                report_id=report_id,
                report_version="2.0",
                pdf_reference=pdf_key,
                json_reference=json_key,
                report_checksum=checksum,
                included_sections=included,
                unavailable_sections=unavailable,
                generation_duration_ms=duration_ms,
            ),
            [f"report_pdf:{pdf_key}", f"report_json:{json_key}"],
            [f"Unavailable sections: {', '.join(unavailable)}"] if unavailable else [],
        )


report_agent = ReportAgent()
