# NailScan-AI Master Engineering Backlog

| ID | Phase | Task | Acceptance Criteria | Status |
|---|---|---|---|---|
| P0-01 | Phase 0 | Audit `nailscan_persistent_v4.zip` integrity & SHA-256 | ZIP valid, SHA-256 verified, 0 unsafe paths/symlinks | DONE |
| P0-02 | Phase 0 | Inspect `.pth` checkpoints & verify `timm` strict loading | All 3 checkpoints verified, shapes match 6 classes | IN_PROGRESS |
| P0-03 | Phase 0 | Generate Phase 0 docs & machine-readable inference contract | Audit, Card, Contract, Limitations, Inventory written | IN_PROGRESS |
| P1-01 | Phase 1 | Initialize monorepo, Python `uv` & Next.js dependencies | Lockfiles generated, linters configured | IN_PROGRESS |
| P1-02 | Phase 1 | Docker Compose (web, api, postgres, minio, proxy) | CPU & GPU profiles, health checks, `.env.example` | PENDING |
| P1-03 | Phase 1 | Database schema (SQLAlchemy + Alembic + ERD) | All required tables, FKs, indexes, migrations | PENDING |
| P2-01 | Phase 2 | Image Quality Assessment engine | Format, size, EXIF, blur, exposure, contrast checks | PENDING |
| P2-02 | Phase 2 | Model Inference engine (DenseNet-201 + T-scaling + abstention) | Real inference, probs sum to 1, concurrency bounded | PENDING |
| P2-03 | Phase 2 | Grad-CAM Explainability engine | Separate grad context, unpadded alignment, DenseNet/ResNet/EffNet | PENDING |
| P3-01 | Phase 3 | Auth, RBAC & Ownership enforcement | Register/login/logout/refresh/me, Argon2id, 4 roles | PENDING |
| P3-02 | Phase 3 | Screening lifecycle, SSE streaming & Object storage | Real state transitions, idempotency, EXIF strip | PENDING |
| P3-03 | Phase 3 | PDF Screening Report generator | ReportLab PDF with original, Grad-CAM, metrics, disclaimer | PENDING |
| P3-04 | Phase 3 | Model Registry, Research, Reviewer & Admin APIs | Real artifact metrics, model activation/rollback, audit logs | PENDING |
| P4-01 | Phase 4 | Design system, theme toggle (Light/Dark), shared layout | Exact design tokens, WCAG 2.2 AA focus/contrast | PENDING |
| P4-02 | Phase 4 | Public pages (Landing, How It Works, Tech, Research, Conditions, FAQ, Legal, Auth) | All routes functional, no fabricated claims | PENDING |
| P4-03 | Phase 4 | Real-time Scanner (Camera + Upload + Quality + SSE Progress) | `getUserMedia`, alignment guide, local checks, real SSE | PENDING |
| P4-04 | Phase 4 | Result workspace + Interactive Grad-CAM viewer + History + Comparison + Reports | Slider, opacity, side-by-side, PDF download, delete | PENDING |
| P5-01 | Phase 5 | Research Evaluation Dashboard (actual artifacts) | Charts for benchmark, loss curves, per-class metrics, confusion matrix | PENDING |
| P5-02 | Phase 5 | Clinical Reviewer & Admin dashboards | Review notes/agreement, user mgmt, model registry, audit logs, health | PENDING |
| P6-01 | Phase 6 | Security hardening & threat model | Security headers, CSP, rate limiting, redaction, docs | PENDING |
| P7-01 | Phase 7 | Automated backend, model, frontend & E2E tests | All tests pass against real trained model | PENDING |
| P7-02 | Phase 7 | Performance benchmarks & live browser verification | Measured p50/p95/p99 latency, desktop + mobile screenshots | PENDING |
| P8-01 | Phase 8 | Independent audit, full docs & final handoff | All 24 docs + traceability matrix verified | PENDING |
