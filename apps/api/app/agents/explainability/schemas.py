from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class ExplainabilityInput(BaseModel):
    screening_id: str
    image_reference: str
    target_class_index: int
    target_class_label: str
    prediction_status: str


class ExplainabilityOutput(BaseModel):
    explanation_status: Literal["AVAILABLE", "UNAVAILABLE", "SKIPPED"]
    explanation_method: str = "gradcam"
    target_class: str
    target_layer: str | None = None
    heatmap_reference: str | None = None
    overlay_reference: str | None = None
    spatial_alignment_metadata: dict[str, Any] = Field(default_factory=dict)
    generation_duration_ms: int = 0
    uncertain_hypothesis_note: str | None = None
    explanation_limitations: str = (
        "The highlighted areas indicate regions that influenced the AI prediction. "
        "They do not establish a medically confirmed disease location."
    )
