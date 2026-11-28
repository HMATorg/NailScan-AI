from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field

OutputT = TypeVar("OutputT")


class AgentExecutionStatus(str, Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    RETRYING = "RETRYING"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"
    CANCELLED = "CANCELLED"
    TIMED_OUT = "TIMED_OUT"


class WorkflowStatus(str, Enum):
    CREATED = "CREATED"
    VALIDATING = "VALIDATING"
    RUNNING = "RUNNING"
    WAITING_FOR_USER = "WAITING_FOR_USER"
    COMPLETED = "COMPLETED"
    COMPLETED_WITH_WARNINGS = "COMPLETED_WITH_WARNINGS"
    REJECTED = "REJECTED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class AgentEventType(str, Enum):
    WORKFLOW_STARTED = "WORKFLOW_STARTED"
    AGENT_QUEUED = "AGENT_QUEUED"
    AGENT_STARTED = "AGENT_STARTED"
    AGENT_COMPLETED = "AGENT_COMPLETED"
    AGENT_FAILED = "AGENT_FAILED"
    AGENT_RETRYING = "AGENT_RETRYING"
    AGENT_SKIPPED = "AGENT_SKIPPED"
    USER_ACTION_REQUIRED = "USER_ACTION_REQUIRED"
    WORKFLOW_COMPLETED = "WORKFLOW_COMPLETED"
    WORKFLOW_COMPLETED_WITH_WARNINGS = "WORKFLOW_COMPLETED_WITH_WARNINGS"
    WORKFLOW_FAILED = "WORKFLOW_FAILED"
    WORKFLOW_CANCELLED = "WORKFLOW_CANCELLED"


class SymptomQuestionnaire(BaseModel):
    """Optional user-reported symptom questionnaire. All fields are skippable."""

    symptom_duration: str | None = Field(default=None, max_length=64)
    pain: bool | None = None
    swelling: bool | None = None
    bleeding: bool | None = None
    discharge: bool | None = None
    recent_injury: bool | None = None
    rapid_changes: bool | None = None
    fever: bool | None = None
    relevant_medical_history: str | None = Field(default=None, max_length=500)


class AgentResult(BaseModel, Generic[OutputT]):
    agent_id: str
    agent_name: str
    agent_version: str
    execution_id: str
    screening_id: str
    trace_id: str
    status: AgentExecutionStatus
    started_at: datetime
    completed_at: datetime
    duration_ms: int
    output: OutputT | None = None
    evidence_references: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    error_code: str | None = None
    retry_count: int = 0


class AgentHealth(BaseModel):
    agent_id: str
    agent_name: str
    agent_version: str
    healthy: bool
    status: str
    details: dict[str, Any] = Field(default_factory=dict)


class AgentMetadata(BaseModel):
    agent_id: str
    agent_key: str
    agent_name: str
    agent_version: str
    description: str
    dependencies: list[str] = Field(default_factory=list)
    tools: list[str] = Field(default_factory=list)
    capabilities: list[str] = Field(default_factory=list)
    active: bool = True
