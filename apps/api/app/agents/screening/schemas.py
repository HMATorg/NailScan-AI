from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.agents.core.contracts import SymptomQuestionnaire


class ScreeningInput(BaseModel):
    screening_id: str
    quality_status: Literal["ACCEPTED", "WARNING", "REJECTED"] | None = None
    prediction_status: str | None = None
    predicted_class_label: str | None = None
    calibrated_confidence: float | None = None
    knowledge_status: str | None = None
    symptoms: SymptomQuestionnaire | None = None


class ScreeningGuidanceOutput(BaseModel):
    guidance_status: Literal["GUIDANCE_AVAILABLE", "INSUFFICIENT_INFORMATION", "RESEARCH_FALLBACK"]
    consultation_recommendation: str
    attention_category: Literal[
        "GENERAL_PROFESSIONAL_REVIEW",
        "PROMPT_PROFESSIONAL_REVIEW",
        "URGENT_MEDICAL_ATTENTION",
        "INSUFFICIENT_INFORMATION",
        "RETAKE_REQUIRED",
    ]
    rule_ids_applied: list[str] = Field(default_factory=list)
    evidence_references: list[str] = Field(default_factory=list)
    reported_symptoms_considered: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    safety_warnings: list[str] = Field(default_factory=list)
    uncertainty_disclosure: str | None = None
    screening_rule_version: str = "2.0.0"
