# Phase II — Multi-Agent Architecture

## 1. Directed Execution Graph & Conditional Routing

```mermaid
flowchart TD
    START([START: POST /workflow/start]) --> A07_INIT["A07 Master Orchestrator<br/>Init ScreeningState + trace_id + Checkpoint #1"]
    A07_INIT --> A01["A01 Image Quality Agent<br/>OpenCV/PIL Integrity, Blur, Exposure, Contrast"]
    A01 --> QGATE{Quality Gate}

    QGATE -->|REJECTED| SKIP_IMG["Skip A02, A03, A04<br/>(AGENT_SKIPPED events)"]
    SKIP_IMG --> A05

    QGATE -->|ACCEPTED / WARNING| A02["A02 Classification Agent<br/>DenseNet-201 + Temp Scaling + Abstention"]
    A02 --> UGATE{Model & Uncertainty Gate}

    UGATE -->|MODEL_UNAVAILABLE| A05
    UGATE -->|PREDICTION_AVAILABLE / UNCERTAIN| PAR["Parallel Dispatch (asyncio.gather)"]

    PAR --> A03["A03 Explainability Agent<br/>Grad-CAM (features.norm5) + Unpad"]
    PAR --> A04["A04 Knowledge Agent<br/>Curated DB Lookup + Hybrid Retrieval + Citations<br/>(No Raw Image Access)"]

    A03 --> MERGE["Orchestrator State Merge + Checkpoint"]
    A04 --> MERGE
    MERGE --> A05["A05 Screening Agent<br/>Versioned Rules + Independent Symptom Safety"]
    A05 --> A06["A06 Report Agent<br/>Structured JSON + Multi-Agent PDF"]
    A06 --> END([END: Finalize Status + SSE Terminal Event])
```

## 2. Database Extensions ERD (`0002_multi_agent_schema`)

```mermaid
erDiagram
    SCREENINGS ||--o{ AGENT_WORKFLOW_RUNS : orchestrates
    AGENT_WORKFLOW_RUNS ||--o{ AGENT_EXECUTIONS : records
    AGENT_WORKFLOW_RUNS ||--o{ AGENT_EVENTS : streams
    AGENT_WORKFLOW_RUNS ||--o{ WORKFLOW_CHECKPOINTS : checkpoints
    AGENT_DEFINITIONS ||--o{ AGENT_EXECUTIONS : defines
    KNOWLEDGE_SOURCES ||--o{ KNOWLEDGE_CHUNKS : cites
    KNOWLEDGE_CONDITIONS ||--o{ KNOWLEDGE_CHUNKS : maps_to
    SCREENINGS ||--o{ SCREENING_GUIDANCE : advises
    SCREENING_RULES ||--o{ SCREENING_GUIDANCE : governs
```

## 3. Security & Privacy Boundaries
- **Least Privilege:** `A04 Knowledge Agent` never receives raw patient photographs—only the canonical class label and uncertainty status.
- **No Raw Binaries in Checkpoints:** `WorkflowCheckpoint.state_reference` stores only authorized `image_reference` keys and SHA-256 checksums.
- **Prompt-Injection Defense:** Retrieved text passes through `sanitize_retrieved_text()` before returning to clients or reports.
- **Sequenced SSE with Replay:** `GET /api/v1/screenings/{id}/workflow/events` emits monotonic `sequence_number` IDs and supports `Last-Event-ID` replay with strict ownership verification.
