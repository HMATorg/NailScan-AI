# NailScan-AI — Explainable Intelligent Nail Disease Screening Platform

NailScan-AI is a full-stack explainable AI web platform for nail condition screening powered by a trained **DenseNet-201** (`nailscan_persistent_v4`) model, calibrated temperature scaling, deterministic image quality assessment, real-time **Grad-CAM** visual explanations, and structured PDF screening reports.

---

## Key Features

- **7-Agent Hybrid Multi-Agent Architecture (`A01`–`A07`):**
  - **A01 Image Quality Agent:** Deterministic OpenCV/PIL integrity, blur, illumination, contrast, and EXIF validation.
  - **A02 Classification Agent:** Calibrated DenseNet-201 inference (`square_pad_128_bicubic`, $T = 1.6902$, $\tau = 0.4505$) across 6 trained categories (`acral_lentiginous_melanoma`, `blue_finger`, `clubbing`, `healthy_nail`, `onychogryphosis`, `pitting`).
  - **A03 Explainability Agent:** Real gradient-based Grad-CAM over `features.norm5` with exact letterbox unpadding and interactive Overlay / Compare Slider / Side-by-Side / Opacity controls.
  - **A04 Knowledge Agent:** Curated authoritative medical knowledge base (AAD, DermNet, MedlinePlus, NHS) with hybrid retrieval, citation validation, prompt-injection sanitization, and zero raw image access.
  - **A05 Screening Agent:** Optional skippable symptom questionnaire and deterministic versioned screening rules with independent warning-symptom safety escalation (even on rejected images or uncertain predictions).
  - **A06 Report Agent:** Consolidates A01–A05 outputs into both a structured v2.0 machine-readable JSON report and a formatted ReportLab PDF screening report.
  - **A07 Master Orchestration Agent:** Directed execution graph with conditional quality & uncertainty gates, parallel `A03 || A04` execution, persistent `workflow_checkpoints`, interruption retry recovery, and sequenced SSE (`Last-Event-ID`) streaming.
- **Real-Time Camera & Multi-Agent Scanner (`/screen`):** Mobile-first `getUserMedia` camera capture with alignment guide, desktop drag-and-drop upload, optional symptom questionnaire, and live 7-agent execution panel.
- **Unified 7-Tab Result Workspace (`/screenings/[id]`):** Overview, Image Quality, AI Explanation (Grad-CAM), Condition Info & Verified Citations, Screening Guidance, Agent Activity Timeline (with retry/resume), and Reports (PDF + JSON).
- **Multi-Role Workspaces:** Guest (ephemeral), Registered User (`/dashboard`, `/history`, `/compare`, `/profile`), Clinical Reviewer (`/reviewer`), and Administrator (`/admin` with Agent Operations, Knowledge & Rules governance, Model Registry, Users, and Audit Logs).
- **Model Evaluation Dashboard (`/research`):** Displays exported validation benchmarks, training/validation loss curves, per-class precision/recall/F1, and the internal test confusion matrix.

---

## Prerequisites

- **Git**
- **Python 3.11 – 3.13** and **[uv](https://docs.astral.sh/uv/)** (for local backend)
- **Node.js 22+** and **npm** (for local frontend)
- **Docker & Docker Compose v2** (for containerized deployment)
- **Trained Model Archive:** `nailscan_persistent_v4.zip` (and optional `nailscan_persistent_v4.sha256`)

> Note: Large `.pth` model weight files are excluded from Git history (`.gitignore`) and installed locally into `artifacts/models/` using the provided verification script.

---

## Installation & Setup

### Step 1: Clone the Repository
```bash
git clone https://github.com/HMATorg/NailScan-AI.git
cd NailScan-AI
```

### Step 2: Install and Verify Trained Model Artifacts
Place `nailscan_persistent_v4.zip` (and `nailscan_persistent_v4.sha256` if available) on your machine, then run:
```bash
python scripts/install_artifacts.py /path/to/nailscan_persistent_v4.zip /path/to/nailscan_persistent_v4.sha256
```
This script verifies the archive SHA-256 checksum, rejects unsafe paths/symlinks, extracts weights into `artifacts/models/` and evaluation data into `artifacts/evaluation/`, and generates `docs/ARTIFACT_INVENTORY.json`.

### Step 3: Configure Environment Variables
```bash
cp .env.example .env
```
Update `SECRET_KEY`, database credentials, and `CORS_ORIGINS` in `.env` before deploying to staging or production.

---

## Running the Application

### Option A: Docker Compose (Recommended)

**CPU-only deployment:**
```bash
docker compose up --build
```

**NVIDIA GPU deployment (requires NVIDIA Container Toolkit):**
```bash
docker compose -f docker-compose.yml -f docker-compose.gpu.yml up --build
```

Services started:
- **Web Frontend:** `http://localhost:3000`
- **Nginx Reverse Proxy:** `http://localhost:8080`
- **FastAPI Backend & OpenAPI Docs:** `http://localhost:8000/api/v1/docs`

### Option B: Local Development (Without Docker)

**1. Start the FastAPI Backend (Terminal 1):**
```bash
cd apps/api
uv sync --python 3.13
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

**2. Start the Next.js Frontend (Terminal 2):**
```bash
cd apps/web
npm install
npm run dev
```
Open `http://localhost:3000` in your browser.

---

## Default Bootstrap Accounts (Local Development)

Seeded automatically on first startup (configurable via `.env`):
- **Administrator:** `admin@nailscan.ai` / `ChangeMeAdmin123!`
- **Clinical Reviewer:** `reviewer@nailscan.ai` / `ChangeMeReviewer123!`
- **Registered User:** Register any new account at `/register`, or screen directly as a guest at `/screen`.

> Change all default passwords and `SECRET_KEY` immediately in non-local environments.

---

## Verification & Automated Tests

**Verify all `.pth` checkpoints, real inference, and Grad-CAM:**
```bash
cd apps/api
uv run python ../../scripts/verify_artifacts.py
```

**Run Backend & Real-Model E2E Tests:**
```bash
cd apps/api
uv run pytest -v
```

**Run Frontend Typecheck, Unit Tests, and Production Build:**
```bash
cd apps/web
npm run typecheck
npm run test
npm run build
```

**Run CPU Inference & Grad-CAM Latency Benchmark:**
```bash
cd apps/api
uv run python ../../scripts/benchmark_inference.py
```

---

## Repository Structure

```text
NailScan-AI/
├── apps/
│   ├── api/                 # FastAPI backend, SQLAlchemy ORM, Alembic, AI/CV engines, pytest suite
│   └── web/                 # Next.js 15 App Router frontend, Tailwind CSS, Recharts, Vitest
├── artifacts/               # Installed model weights (.gitignore'd) & evaluation artifacts
├── infrastructure/          # Dockerfiles (api, web) and Nginx reverse proxy config
├── packages/                # Machine-readable inference contract & design tokens
├── scripts/                 # Artifact installer, checkpoint verifier, latency benchmark
├── docs/                    # Architecture, ERD, API, security, test, performance & handoff docs
├── docker-compose.yml       # Full stack (Postgres, MinIO, Valkey, API, Web, Proxy)
├── docker-compose.gpu.yml   # NVIDIA GPU override profile
└── .env.example             # Environment variable template
```

---

## Documentation Index

- [Project Overview](docs/PROJECT_OVERVIEW.md) | [SRS](docs/SRS.md)
- [System Architecture](docs/SYSTEM_ARCHITECTURE.md) | [Architecture Decisions](docs/ARCHITECTURE_DECISIONS.md)
- [Database Design & ERD](docs/DATABASE_DESIGN.md) | [API Documentation](docs/API_DOCUMENTATION.md)
- [Model Artifact Audit](docs/MODEL_ARTIFACT_AUDIT.md) | [Inference Contract](docs/INFERENCE_CONTRACT.md)
- [Model Card](docs/MODEL_CARD.md) | [Research Limitations](docs/RESEARCH_LIMITATIONS.md)
- [UI/UX Design System](docs/UI_UX_DESIGN_SYSTEM.md)
- [Security Architecture](docs/SECURITY_ARCHITECTURE.md) | [Threat Model](docs/THREAT_MODEL.md)
- [Test Plan](docs/TEST_PLAN.md) | [Test Report](docs/TEST_REPORT.md) | [Performance Report](docs/PERFORMANCE_REPORT.md)
- [Deployment Guide](docs/DEPLOYMENT_GUIDE.md) | [User Manual](docs/USER_MANUAL.md) | [Admin Manual](docs/ADMIN_MANUAL.md) | [Maintenance Guide](docs/MAINTENANCE_GUIDE.md)
- [Final Handoff](docs/FINAL_HANDOFF.md)
- **Phase II Multi-Agent Docs:** [Multi-Agent Architecture](docs/agentic/MULTI_AGENT_ARCHITECTURE.md) | [Agent Specifications](docs/agentic/AGENT_SPECIFICATIONS.md) | [Knowledge & Screening Policy](docs/agentic/KNOWLEDGE_AND_SCREENING_POLICY.md) | [Phase II Test Report](docs/agentic/TEST_AND_PERFORMANCE_REPORT.md) | [Phase II Traceability](docs/agentic/REQUIREMENTS_TRACEABILITY.md) | [Phase II Final Handoff](docs/agentic/FINAL_HANDOFF.md)
