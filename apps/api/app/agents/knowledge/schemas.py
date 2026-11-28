from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class KnowledgeInput(BaseModel):
    screening_id: str
    predicted_class_label: str | None = None
    prediction_status: str = "PREDICTION_AVAILABLE"
    query_terms: list[str] = Field(default_factory=list)


class CitationItem(BaseModel):
    source_id: str
    title: str
    organization: str
    source_url: str
    publication_date: str | None = None
    content_version: str = "1.0"
    review_status: str = "APPROVED"


class KnowledgeOutput(BaseModel):
    knowledge_status: Literal["AVAILABLE", "KNOWLEDGE_UNAVAILABLE", "UNCERTAIN_SUPPRESSED"]
    condition_name: str | None = None
    canonical_class: str | None = None
    educational_summary: str | None = None
    possible_causes: list[str] = Field(default_factory=list)
    common_symptoms: list[str] = Field(default_factory=list)
    risk_factors: list[str] = Field(default_factory=list)
    general_precautions: list[str] = Field(default_factory=list)
    consultation_guidance: str | None = None
    citations: list[CitationItem] = Field(default_factory=list)
    retrieved_excerpts: list[str] = Field(default_factory=list)
    evidence_version: str = "2.0.0"
    review_status: str = "APPROVED"
    limitations: str = (
        "Educational content is general reference material retrieved for the predicted category "
        "and does not confirm that you have this condition."
    )
