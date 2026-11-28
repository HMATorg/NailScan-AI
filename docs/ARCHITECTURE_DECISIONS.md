# Architecture Decision Records (ADRs)

## ADR-001: Modular Monolith with Isolated Inference Service Boundary
- **Decision:** Build the FastAPI backend as a modular monolith (`apps/api/app/modules/*`) with the PyTorch/timm inference and Grad-CAM engines isolated behind explicit service classes (`InferenceEngine`, `GradCAMEngine`) guarded by `asyncio.Semaphore` concurrency limits.
- **Rationale:** Avoids premature distributed microservice overhead while ensuring inference, reporting, and background workers can be extracted into separate services later without breaking API contracts.

## ADR-002: Database Dual-Mode Support (PostgreSQL Primary + SQLite Local Fallback)
- **Decision:** Use SQLAlchemy 2.0 async ORM + Alembic migrations targeting PostgreSQL (`asyncpg`) in Docker/production, while supporting `sqlite+aiosqlite` for fast local development and automated test suites when PostgreSQL is not running locally.
- **Rationale:** Guarantees full relational schema fidelity, UUID primary keys, foreign keys, and indexes in production while allowing zero-friction local verification and CI execution.

## ADR-003: Exact Artifact Preprocessing Fidelity (`square_pad_128_bicubic`)
- **Decision:** Replicate the exact training preprocessing (`exif_transpose`, RGB conversion, centered square letterbox pad with RGB `(128, 128, 128)`, `BICUBIC` resize to `224x224`, ImageNet normalization) and store letterbox metadata so Grad-CAM heatmaps are accurately unpadded back to original image coordinates.
- **Rationale:** Prevents distribution shift between training and production inference and ensures spatial accuracy of Grad-CAM overlays.

## ADR-004: Safe Checkpoint Loading & Immutable Model Registry
- **Decision:** Load checkpoints exclusively from trusted local artifact mounts using `torch.load(..., map_location=device, weights_only=True)` after SHA-256 verification. Never allow arbitrary user uploads to become executable checkpoints.
- **Rationale:** Eliminates pickle deserialization RCE risks and enforces reproducible, auditable model governance.

## ADR-005: Session & Cookie Security with JWT + Argon2id
- **Decision:** Hash passwords with Argon2id (`argon2-cffi`). Issue signed JWT access and refresh tokens via `HttpOnly`, `SameSite=Lax` (and `Secure` in production) cookies alongside `Authorization: Bearer` header support for API clients.
- **Rationale:** Protects against credential cracking and XSS token exfiltration while supporting both browser sessions and programmatic API access.

## ADR-006: Event-Driven Screening Lifecycle via SSE + Polling Fallback
- **Decision:** Persist every screening stage transition (`CREATED` -> `VALIDATING` -> `QUALITY_CHECK` -> `PREPROCESSING` -> `INFERENCE` -> `CALIBRATING` -> `EXPLAINABILITY` -> `COMPLETED`/`FAILED`/`CANCELLED`) in `screening_events` and stream them via Server-Sent Events (`GET /api/v1/screenings/{id}/events`), with `GET /api/v1/screenings/{id}/status` as polling fallback.
- **Rationale:** Delivers real backend-driven progress to the UI without fabricated progress timers.

## ADR-007: Object Storage Abstraction (S3/MinIO + Local Private Store)
- **Decision:** Abstract image/heatmap/PDF persistence behind `StorageService` supporting S3-compatible buckets (MinIO/AWS S3) and private local filesystem storage with randomized UUID keys, EXIF stripping, and ownership-verified short-lived access.
- **Rationale:** Keeps large binaries out of PostgreSQL and prevents unauthenticated UUID enumeration.
