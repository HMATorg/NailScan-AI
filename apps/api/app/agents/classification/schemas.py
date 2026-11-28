from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class ClassificationInput(BaseModel):
    screening_id: str
    image_reference: str
    quality_status: Literal["ACCEPTED", "WARNING", "REJECTED"]


class AlternativePrediction(BaseModel):
    class_index: int
    class_label: str
    probability: float
    ranking: int


class ClassificationOutput(BaseModel):
    prediction_status: Literal[
        "PREDICTION_AVAILABLE",
        "UNCERTAIN_PREDICTION",
        "MODEL_UNAVAILABLE",
        "INVALID_INPUT",
    ]
    predicted_class_id: int | None = None
    predicted_class_label: str | None = None
    calibrated_confidence: float | None = None
    alternative_predictions: list[AlternativePrediction] = Field(default_factory=list)
    temperature: float | None = None
    abstention_threshold: float | None = None
    abstention_reason: str | None = None
    model_architecture: str | None = None
    model_version: str | None = None
    preprocessing_version: str = "square_pad_128_bicubic_v4"
    inference_duration_ms: int = 0
