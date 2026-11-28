# Agent Specifications (A01 – A07)

All seven agents inherit from `BaseAgent[InputT, OutputT]` ([base_agent.py](file:///d:/NailScan-AI/apps/api/app/agents/core/base_agent.py)), are explicitly registered in `agent_registry` ([registry.py](file:///d:/NailScan-AI/apps/api/app/agents/core/registry.py)), enforce typed Pydantic v2 input/output contracts, return standardized `AgentResult`, and emit structured telemetry with shared `trace_id`.

| ID | Agent Name | Module | Dependencies | Primary Output Statuses | Timeout / Retries |
|---|---|---|---|---|---|
| **A01** | Image Quality Agent | `app/agents/image_quality/agent.py` | None | `ACCEPTED`, `WARNING`, `REJECTED` (`nail_presence_status=NOT_ASSESSED`) | 15s / 0 |
| **A02** | Classification Agent | `app/agents/classification/agent.py` | `A01` | `PREDICTION_AVAILABLE`, `UNCERTAIN_PREDICTION`, `MODEL_UNAVAILABLE`, `INVALID_INPUT` | 60s / 1 |
| **A03** | Explainability Agent | `app/agents/explainability/agent.py` | `A02` | `AVAILABLE`, `UNAVAILABLE`, `SKIPPED` | 45s / 0 |
| **A04** | Knowledge Agent | `app/agents/knowledge/agent.py` | `A02` | `AVAILABLE`, `KNOWLEDGE_UNAVAILABLE`, `UNCERTAIN_SUPPRESSED` | 15s / 1 |
| **A05** | Screening Agent | `app/agents/screening/agent.py` | `A01`, `A02`, `A04` | `GENERAL_PROFESSIONAL_REVIEW`, `PROMPT_PROFESSIONAL_REVIEW`, `URGENT_MEDICAL_ATTENTION`, `INSUFFICIENT_INFORMATION`, `RETAKE_REQUIRED` | 15s / 0 |
| **A06** | Report Agent | `app/agents/report/agent.py` | `A01`–`A05` | `READY`, `PARTIAL`, `FAILED` | 30s / 1 |
| **A07** | Master Orchestration Agent | `app/agents/orchestrator/agent.py` | `A01`–`A06` | `COMPLETED`, `COMPLETED_WITH_WARNINGS`, `REJECTED`, `FAILED`, `CANCELLED` | Workflow-level |
