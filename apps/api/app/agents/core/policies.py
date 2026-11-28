from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AgentPolicy:
    timeout_seconds: float = 30.0
    max_retries: int = 1
    retry_backoff_seconds: float = 0.4


DEFAULT_POLICY = AgentPolicy(timeout_seconds=30.0, max_retries=1, retry_backoff_seconds=0.3)
QUALITY_POLICY = AgentPolicy(timeout_seconds=15.0, max_retries=0)
INFERENCE_POLICY = AgentPolicy(timeout_seconds=60.0, max_retries=1, retry_backoff_seconds=0.5)
GRADCAM_POLICY = AgentPolicy(timeout_seconds=45.0, max_retries=0)
KNOWLEDGE_POLICY = AgentPolicy(timeout_seconds=15.0, max_retries=1, retry_backoff_seconds=0.2)
SCREENING_POLICY = AgentPolicy(timeout_seconds=15.0, max_retries=0)
REPORT_POLICY = AgentPolicy(timeout_seconds=30.0, max_retries=1, retry_backoff_seconds=0.4)
