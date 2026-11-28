from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, Field

from app.agents.core.contracts import SymptomQuestionnaire, WorkflowStatus

# Strict per-agent write ownership map
AGENT_STATE_FIELD_MAP: dict[str, str] = {
    "A01": "quality_result",
    "A02": "classification_result",
    "A03": "explainability_result",
    "A04": "knowledge_result",
    "A05": "screening_guidance_result",
    "A06": "report_result",
}


class ScreeningState(BaseModel):
    """Typed shared state owned and persisted by the Master Orchestration Agent.
    Never stores raw image binaries—only authorized image_reference & image_checksum.
    """

    screening_id: str
    workflow_run_id: str
    user_id: str | None = None
    session_id: str | None = None
    trace_id: str
    workflow_version: str = "2.0.0"
    model_version: str | None = None

    image_reference: str | None = None
    image_checksum: str | None = None
    user_consent: bool = False
    body_site: str | None = None
    user_notes: str | None = None
    symptom_questionnaire: SymptomQuestionnaire | None = None

    # Agent-owned output slots (serialized dicts for clean JSON checkpointing)
    quality_result: dict[str, Any] | None = None
    classification_result: dict[str, Any] | None = None
    explainability_result: dict[str, Any] | None = None
    knowledge_result: dict[str, Any] | None = None
    screening_guidance_result: dict[str, Any] | None = None
    report_result: dict[str, Any] | None = None

    # Execution tracking owned by A07 Master Orchestrator
    agent_execution_records: dict[str, dict[str, Any]] = Field(default_factory=dict)
    completed_agents: list[str] = Field(default_factory=list)
    pending_agents: list[str] = Field(default_factory=list)
    failed_agents: list[str] = Field(default_factory=list)
    skipped_agents: list[str] = Field(default_factory=list)

    workflow_status: WorkflowStatus = WorkflowStatus.CREATED
    warnings: list[str] = Field(default_factory=list)
    started_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    completed_at: datetime | None = None

    def set_agent_output(self, agent_id: str, output_dict: dict[str, Any] | None) -> None:
        field_name = AGENT_STATE_FIELD_MAP.get(agent_id)
        if not field_name:
            raise ValueError(f"Agent '{agent_id}' is not authorized to write a dedicated state field.")
        setattr(self, field_name, output_dict)
        self.updated_at = datetime.now(UTC)

    def record_agent_result(self, agent_id: str, result_dump: dict[str, Any], status: str) -> None:
        self.agent_execution_records[agent_id] = result_dump
        if agent_id in self.pending_agents:
            self.pending_agents.remove(agent_id)
        if status == "SUCCEEDED":
            if agent_id not in self.completed_agents:
                self.completed_agents.append(agent_id)
        elif status == "SKIPPED":
            if agent_id not in self.skipped_agents:
                self.skipped_agents.append(agent_id)
        elif status in ("FAILED", "TIMED_OUT"):
            if agent_id not in self.failed_agents:
                self.failed_agents.append(agent_id)
        self.updated_at = datetime.now(UTC)
