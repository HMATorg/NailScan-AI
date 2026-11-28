from __future__ import annotations

import asyncio
import io
import math

from PIL import Image

from app.agents.classification.schemas import (
    AlternativePrediction,
    ClassificationInput,
    ClassificationOutput,
)
from app.agents.core.base_agent import BaseAgent
from app.agents.core.context import AgentContext
from app.agents.core.contracts import AgentHealth
from app.agents.core.exceptions import AgentPreconditionError
from app.agents.core.policies import INFERENCE_POLICY
from app.modules.inference.engine import ABSTENTION_MESSAGE, inference_engine
from app.modules.storage.service import storage_service


class ClassificationAgent(BaseAgent[ClassificationInput, ClassificationOutput]):
    agent_id = "A02"
    agent_key = "classification"
    agent_name = "Classification Agent"
    agent_version = "2.0.0"
    description = (
        "Executes calibrated deep learning classification using the verified trained champion checkpoint, "
        "frozen preprocessing, temperature scaling, and abstention thresholding."
    )
    dependencies = ["A01"]
    tools = [
        "square_pad_128_bicubic_preprocessor",
        "timm_champion_cnn_runtime",
        "temperature_scaling_calibrator",
        "abstention_threshold_evaluator",
    ]
    capabilities = ["calibrated_classification", "uncertainty_abstention"]
    input_schema = ClassificationInput
    output_schema = ClassificationOutput
    policy = INFERENCE_POLICY

    def validate_preconditions(self, payload: ClassificationInput, ctx: AgentContext) -> None:
        if payload.quality_status == "REJECTED":
            raise AgentPreconditionError("Classification cannot run on a quality-rejected image.")

    async def health_check(self) -> AgentHealth:
        return AgentHealth(
            agent_id=self.agent_id,
            agent_name=self.agent_name,
            agent_version=self.agent_version,
            healthy=inference_engine.is_ready,
            status="healthy" if inference_engine.is_ready else "degraded",
            details={
                "architecture": inference_engine.architecture or None,
                "model_version": inference_engine.model_version or None,
                "device": str(inference_engine.device),
                "error": inference_engine.load_error,
            },
        )

    async def execute(
        self, payload: ClassificationInput, ctx: AgentContext
    ) -> tuple[ClassificationOutput, list[str], list[str]]:
        if not inference_engine.is_ready:
            return (
                ClassificationOutput(
                    prediction_status="MODEL_UNAVAILABLE",
                    abstention_reason="Trained model inference runtime is currently unavailable.",
                ),
                [],
                ["Model inference runtime unavailable."],
            )

        pil_img: Image.Image | None = ctx.ephemeral_cache.get("pil_image")
        if pil_img is None:
            raw = await asyncio.to_thread(storage_service.get_bytes, payload.image_reference)
            pil_img = Image.open(io.BytesIO(raw)).convert("RGB")
            ctx.ephemeral_cache["pil_image"] = pil_img

        inf_out = await inference_engine.predict(pil_img)

        # Validate finite numerical outputs and probability sum
        for p in inf_out.predictions:
            if not math.isfinite(p.probability) or p.probability < 0.0 or p.probability > 1.0:
                return (
                    ClassificationOutput(
                        prediction_status="INVALID_INPUT",
                        abstention_reason="Model produced non-finite probability output.",
                    ),
                    [],
                    ["Non-finite probability output detected."],
                )

        # Cache tensor & letterbox metadata ephemerally for Explainability Agent (A03)
        ctx.ephemeral_cache["input_tensor_cpu"] = inf_out.input_tensor
        ctx.ephemeral_cache["letterbox_meta"] = inf_out.letterbox
        ctx.ephemeral_cache["predicted_index"] = inf_out.predicted_index

        warnings: list[str] = []
        if inf_out.abstained:
            warnings.append(ABSTENTION_MESSAGE)

        output = ClassificationOutput(
            prediction_status=inf_out.outcome,  # type: ignore[arg-type]
            predicted_class_id=inf_out.predicted_index,
            predicted_class_label=inf_out.predicted_class,
            calibrated_confidence=inf_out.calibrated_confidence,
            alternative_predictions=[
                AlternativePrediction(
                    class_index=p.class_index,
                    class_label=p.class_label,
                    probability=p.probability,
                    ranking=p.ranking,
                )
                for p in inf_out.predictions
            ],
            temperature=inf_out.temperature,
            abstention_threshold=inf_out.confidence_threshold,
            abstention_reason=inf_out.abstention_message,
            model_architecture=inf_out.architecture,
            model_version=inf_out.model_version,
            preprocessing_version=str(
                inference_engine.config.get("preprocessing", {}).get("resize", "square_pad_128_bicubic")
            ),
            inference_duration_ms=inf_out.duration_ms,
        )
        evidence_refs = [
            f"model:{inf_out.model_version}",
            f"checkpoint_sha256:{inference_engine.checkpoint_sha256[:16]}",
            f"temperature:{inf_out.temperature:.4f}",
        ]
        return output, evidence_refs, warnings


classification_agent = ClassificationAgent()
