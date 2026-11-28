from __future__ import annotations

import asyncio

from app.agents.core.base_agent import BaseAgent
from app.agents.core.context import AgentContext
from app.agents.core.exceptions import AgentPreconditionError
from app.agents.core.policies import QUALITY_POLICY
from app.agents.image_quality.schemas import ImageQualityInput, ImageQualityOutput
from app.modules.quality.service import QUALITY_ENGINE_VERSION, quality_engine
from app.modules.storage.service import storage_service


class ImageQualityAgent(BaseAgent[ImageQualityInput, ImageQualityOutput]):
    agent_id = "A01"
    agent_key = "image_quality"
    agent_name = "Image Quality Agent"
    agent_version = "2.0.0"
    description = (
        "Evaluates image integrity, resolution, sharpness, illumination, contrast, and EXIF orientation "
        "before model classification."
    )
    dependencies = []
    tools = [
        "image_decoder",
        "integrity_validator",
        "laplacian_blur_detector",
        "brightness_exposure_analyzer",
        "contrast_estimator",
        "exif_orientation_corrector",
    ]
    capabilities = ["deterministic_cv_quality_gate", "retake_guidance"]
    input_schema = ImageQualityInput
    output_schema = ImageQualityOutput
    policy = QUALITY_POLICY

    def validate_preconditions(self, payload: ImageQualityInput, ctx: AgentContext) -> None:
        if not payload.image_reference and "raw_image_bytes" not in ctx.ephemeral_cache:
            raise AgentPreconditionError("Image reference or image bytes required for quality assessment.")

    async def execute(
        self, payload: ImageQualityInput, ctx: AgentContext
    ) -> tuple[ImageQualityOutput, list[str], list[str]]:
        raw_bytes = ctx.ephemeral_cache.get("raw_image_bytes")
        if raw_bytes is None and payload.image_reference:
            raw_bytes = await asyncio.to_thread(storage_service.get_bytes, payload.image_reference)

        q_res, decoded_img = await asyncio.to_thread(quality_engine.assess, raw_bytes)
        if decoded_img is not None:
            ctx.ephemeral_cache["pil_image"] = decoded_img

        checks_map = {c.name: c for c in q_res.checks}
        blur = checks_map.get("blur_sharpness")
        illum = checks_map.get("illumination")
        contrast = checks_map.get("contrast")
        fmt_chk = checks_map.get("image_format")

        exposure_status = "NORMAL"
        if illum:
            if illum.status == "FAIL":
                val = float(illum.measured) if isinstance(illum.measured, (int, float)) else 0.0
                exposure_status = "UNDEREXPOSED" if val < 100 else "OVEREXPOSED"
            elif illum.status == "WARNING":
                exposure_status = "SUBOPTIMAL"

        failed = [c.name for c in q_res.checks if c.status == "FAIL"]
        warnings = [c.guidance for c in q_res.checks if c.status == "WARNING" and c.guidance]

        output = ImageQualityOutput(
            quality_status=q_res.status,  # type: ignore[arg-type]
            blur_measurement=float(blur.measured) if blur and isinstance(blur.measured, (int, float)) else None,
            brightness_measurement=float(illum.measured) if illum and isinstance(illum.measured, (int, float)) else None,
            contrast_measurement=float(contrast.measured) if contrast and isinstance(contrast.measured, (int, float)) else None,
            exposure_status=exposure_status,
            image_width=q_res.width,
            image_height=q_res.height,
            image_format=str(fmt_chk.measured) if fmt_chk else q_res.mime_type,
            nail_presence_status="NOT_ASSESSED",
            failed_checks=failed,
            retake_instructions=q_res.guidance,
            quality_engine_version=QUALITY_ENGINE_VERSION,
            checks=[c.to_dict() for c in q_res.checks],
            limitation_note=q_res.limitation_note,
        )
        evidence_refs = [f"quality_engine:v{QUALITY_ENGINE_VERSION}"]
        if payload.image_checksum:
            evidence_refs.append(f"image_sha256:{payload.image_checksum[:16]}")
        return output, evidence_refs, warnings


image_quality_agent = ImageQualityAgent()
