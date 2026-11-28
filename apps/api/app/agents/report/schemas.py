from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class ReportInput(BaseModel):
    screening_id: str
    workflow_run_id: str
    trace_id: str
    user_display_name: str | None = None
    body_site: str | None = None
    image_reference: str | None = None
    quality_result: dict[str, Any] | None = None
    classification_result: dict[str, Any] | None = None
    explainability_result: dict[str, Any] | None = None
    knowledge_result: dict[str, Any] | None = None
    screening_guidance_result: dict[str, Any] | None = None
    agent_execution_records: dict[str, dict[str, Any]] = Field(default_factory=dict)


class ReportOutput(BaseModel):
    report_status: Literal["READY", "PARTIAL", "FAILED"]
    report_id: str | None = None
    report_version: str = "2.0"
    pdf_reference: str | None = None
    json_reference: str | None = None
    report_checksum: str | None = None
    included_sections: list[str] = Field(default_factory=list)
    unavailable_sections: list[str] = Field(default_factory=list)
    generation_duration_ms: int = 0
