# System Architecture

## 1. High-Level Topology

```mermaid
flowchart LR
    User["Mobile / Desktop Browser"] --> Proxy["Nginx Reverse Proxy (:8080)"]
    Proxy --> Web["Next.js App Router (:3000)"]
    Proxy --> API["FastAPI Modular Monolith (:8000)"]
    Web -->|/api/v1/* rewrite| API

    subgraph Backend["FastAPI Backend & Isolated AI Runtime"]
        API --> Auth["Auth & RBAC (Argon2id + JWT)"]
        API --> Quality["Image Quality Engine (OpenCV/PIL)"]
        API --> Inf["Inference Engine (DenseNet-201 / timm)"]
        API --> CAM["Grad-CAM Engine (Isolated Grad Context)"]
        API --> PDF["PDF Report Generator (ReportLab)"]
    end

    API --> DB[("PostgreSQL / SQLite")]
    API --> Obj[("MinIO S3 / Private Storage")]
    Inf --> Art[("Read-Only Artifacts Mount")]
```

## 2. Real-Time Screening Sequence

```mermaid
sequenceDiagram
    actor U as User
    participant W as Next.js Scanner
    participant A as FastAPI API
    participant Q as Quality Engine
    participant M as DenseNet-201 & Grad-CAM
    participant S as Private Storage

    U->>W: Capture or Upload Nail Photo + Consent
    W->>A: POST /api/v1/screenings (Idempotency-Key)
    A-->>W: 201 Created (screening_id)
    W->>A: POST /api/v1/screenings/{id}/image
    A->>Q: Deterministic Quality Checks
    Q-->>A: ACCEPTED / WARNING / REJECTED
    A->>S: Strip EXIF & Store Original (UUID Key)
    A-->>W: Quality Result
    W->>A: POST /api/v1/screenings/{id}/analyze
    W->>A: GET /api/v1/screenings/{id}/events (SSE)
    A->>M: Preprocess (square_pad_128_bicubic) + Inference + Temp Scaling
    A->>M: Grad-CAM (features.norm5) + Unpad Alignment
    A->>S: Store Heatmap & Overlay PNGs
    A-->>W: SSE stage=COMPLETED
    W->>U: Render Result Workspace & Grad-CAM Controls
```

## 3. Architectural Principles
- **Modular Monolith with Extraction Seams:** `apps/api/app/modules/*` cleanly isolates `inference`, `quality`, `explainability`, `reports`, `storage`, `research`, `audit`, and `auth`.
- **Bounded Concurrency:** `asyncio.Semaphore` bounds simultaneous inference and Grad-CAM executions to prevent memory exhaustion.
- **Graceful Degradation:** If Grad-CAM fails, the valid classification result is preserved. If model artifacts are missing, the API serves health/degraded status rather than returning fabricated predictions.
