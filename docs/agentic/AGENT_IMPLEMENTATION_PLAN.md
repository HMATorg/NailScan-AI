# Phase II — Multi-Agent Implementation Plan

## Execution Phases
1. **Phase A (Baseline Audit):** Verify existing tests, create `BASELINE_AUDIT.md`, `GAP_ANALYSIS.md`, `AGENT_IMPLEMENTATION_PLAN.md`.
2. **Phase B (Core Agent Framework & DB Schema):**
   - `app/agents/core/`: `base_agent.py`, `contracts.py`, `context.py`, `state.py`, `registry.py`, `events.py`, `exceptions.py`, `policies.py`, `telemetry.py`.
   - Extend `app/database/models.py` with 10 new multi-agent, knowledge, and screening-rule tables + Alembic migration `0002_multi_agent_schema.py` + `seed.py` updates.
3. **Phase C (Agents A01–A03 Adapters):** Wrap validated `quality_engine`, `inference_engine`, and `gradcam_engine` cleanly with zero duplicated ML logic.
4. **Phase D (A04 Knowledge Agent):** Curated authoritative condition knowledge base (NHS, MedlinePlus, AAD, DermNet, peer-reviewed references), hybrid TF-IDF/cosine + keyword retriever, citation validator, prompt-injection sanitizer, `KNOWLEDGE_UNAVAILABLE` fallback.
5. **Phase E (A05 Screening Agent):** Optional symptom questionnaire schema, versioned deterministic screening rule engine, independent warning-symptom safety evaluation (runs even on `REJECTED` images or `UNCERTAIN_PREDICTION`), research-safe fallback when rules lack clinical approval.
6. **Phase F (A06 Report Agent):** Structured multi-agent aggregator, machine-readable JSON report, and upgraded multi-agent PDF report.
7. **Phase G (A07 Master Orchestrator & APIs):** Directed graph with conditional routing, parallel `A03 || A04` execution, persistent checkpoints, interruption recovery, sequenced SSE events with `Last-Event-ID` replay, and all Phase II REST endpoints (`/workflow/*`, `/agents/*`, `/knowledge/*`, `/admin/agents*`).
8. **Phase H (Frontend Integration):** Optional symptom questionnaire in `/screen`, live 7-agent execution workspace, 7-tab unified result workspace in `/screenings/[id]`, and Admin Agent Operations + Knowledge Management consoles.
9. **Phase I & J (Verification, Benchmarks, Live Browser Check & Handoff):** Comprehensive unit + integration + real-model orchestration tests, latency benchmarks, live browser verification, complete `docs/agentic/*.md` suite, and Git push.

## Architecture Decision: Custom Typed Directed Graph vs. LangGraph
We implement a **typed deterministic directed graph state machine** (`app/agents/orchestrator/graph.py`) backed by PostgreSQL/SQLite `workflow_checkpoints` and Pydantic v2 state contracts rather than adding LangGraph. This eliminates heavyweight external graph dependencies while delivering full checkpoint persistence, parallel node execution (`asyncio.gather`), conditional routing, bounded retries, timeouts, and exact `Last-Event-ID` SSE replay cleanly inside our async FastAPI runtime.
