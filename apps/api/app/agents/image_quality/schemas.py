from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class ImageQualityInput(BaseModel):
    screening_id: str
    image_reference: str | None = None
    image_checksum: str | None = None


class ImageQualityOutput(BaseModel):
    quality_status: Literal["ACCEPTED", "WARNING", "REJECTED"]
    blur_measurement: float | None = None
    brightness_measurement: float | None = None
    contrast_measurement: float | None = None
    exposure_status: str = "UNKNOWN"
    image_width: int = 0
    image_height: int = 0
    image_format: str = "UNKNOWN"
    nail_presence_status: Literal["NOT_ASSESSED", "DETECTED", "NOT_DETECTED"] = "NOT_ASSESSED"
    failed_checks: list[str] = Field(default_factory=list)
    retake_instructions: list[str] = Field(default_factory=list)
    quality_engine_version: str = "1.0.0"
    checks: list[dict[str, Any]] = Field(default_factory=list)
    limitation_note: str = (
        "Technical image quality checks do not verify that a human nail is present in the photograph."
    )
