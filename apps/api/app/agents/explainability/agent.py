from __future__ import annotations

import asyncio
import io

from PIL import Image

from app.agents.core.base_agent import BaseAgent
from app.agents.core.context import AgentContext
from app.agents.core.policies import GRADCAM_POLICY
from app.agents.explainability.schemas import ExplainabilityInput, ExplainabilityOutput
from app.modules.explainability.gradcam import gradcam_engine
from app.modules.inference.engine import inference_engine
from app.modules.storage.service import storage_service


class ExplainabilityAgent(BaseAgent[ExplainabilityInput, ExplainabilityOutput]):
    agent_id = "A03"
    agent_key = "explainability"
    agent_name = "Explainability Agent"
    agent_version = "2.0.0"
    description = (
        "Generates genuine gradient-weighted Class Activation Maps (Grad-CAM) in an isolated "
        "gradient-enabled context with exact letterbox unpadding."
    )
    dependencies = ["A02"]
    tools = [
        "gradcam_hook_extractor",
        "letterbox_spatial_unpadder",
        "turbo_heatmap_renderer",
    ]
    capabilities = ["gradcam_attribution", "spatial_unpadding"]
    input_schema = ExplainabilityInput
    output_schema = ExplainabilityOutput
    policy = GRADCAM_POLICY

    async def execute(
        self, payload: ExplainabilityInput, ctx: AgentContext
    ) -> tuple[ExplainabilityOutput, list[str], list[str]]:
        if not inference_engine.is_ready:
            return (
                ExplainabilityOutput(
                    explanation_status="UNAVAILABLE",
                    target_class=payload.target_class_label,
                ),
                [],
                ["Model unavailable; Grad-CAM explanation skipped."],
            )

        pil_img: Image.Image | None = ctx.ephemeral_cache.get("pil_image")
        if pil_img is None:
            raw = await asyncio.to_thread(storage_service.get_bytes, payload.image_reference)
            pil_img = Image.open(io.BytesIO(raw)).convert("RGB")
            ctx.ephemeral_cache["pil_image"] = pil_img

        tensor_cpu = ctx.ephemeral_cache.get("input_tensor_cpu")
        letterbox = ctx.ephemeral_cache.get("letterbox_meta")
        if tensor_cpu is None or letterbox is None:
            tensor_cpu, letterbox = inference_engine.preprocess(pil_img)

        cam_out = await gradcam_engine.generate(
            engine=inference_engine,
            original_image=pil_img,
            input_tensor_cpu=tensor_cpu,
            target_index=payload.target_class_index,
            target_class=payload.target_class_label,
            letterbox=letterbox,
        )

        heat_key = storage_service.generate_key("gradcam", "png")
        overlay_key = storage_service.generate_key("gradcam", "png")
        await asyncio.to_thread(storage_service.put_bytes, heat_key, cam_out.heatmap_png, "image/png")
        await asyncio.to_thread(storage_service.put_bytes, overlay_key, cam_out.overlay_png, "image/png")

        uncertain_note = (
            "Visual explanation corresponds to an uncertain model hypothesis below the confidence threshold."
            if payload.prediction_status == "UNCERTAIN_PREDICTION"
            else None
        )
        warnings = [uncertain_note] if uncertain_note else []

        output = ExplainabilityOutput(
            explanation_status="AVAILABLE",
            explanation_method="gradcam",
            target_class=cam_out.target_class,
            target_layer=cam_out.target_layer,
            heatmap_reference=heat_key,
            overlay_reference=overlay_key,
            spatial_alignment_metadata={
                "orig_width": letterbox.orig_w,
                "orig_height": letterbox.orig_h,
                "letterbox_side": letterbox.side,
                "pad_left": letterbox.pad_left,
                "pad_top": letterbox.pad_top,
                "model_input_size": letterbox.target_size,
            },
            generation_duration_ms=cam_out.duration_ms,
            uncertain_hypothesis_note=uncertain_note,
        )
        evidence_refs = [f"gradcam_layer:{cam_out.target_layer}", f"architecture:{inference_engine.architecture}"]
        return output, evidence_refs, warnings


explainability_agent = ExplainabilityAgent()
