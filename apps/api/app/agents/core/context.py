from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class AgentContext:
    screening_id: str
    workflow_run_id: str
    trace_id: str
    user_id: str | None = None
    session_id: str | None = None
    workflow_version: str = "2.0.0"
    model_version: str | None = None
    # Ephemeral in-memory cache (never persisted to checkpoints) to avoid redundant image decoding
    ephemeral_cache: dict[str, Any] = field(default_factory=dict)
