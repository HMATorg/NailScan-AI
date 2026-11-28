# NailScan-AI — Explainable Intelligent Nail Disease Screening Platform

NailScan-AI is a full-stack explainable AI web platform for nail condition screening powered by a trained **DenseNet-201** (`nailscan_persistent_v4`) model, calibrated temperature scaling, deterministic image quality assessment, real-time **Grad-CAM** visual explanations, and structured PDF screening reports.

---

## Key Features

- **Real-Time Camera & Image Upload (`/screen`):** Mobile-first `getUserMedia` camera capture with alignment guide, front/rear camera switching, desktop drag-and-drop upload, local preview checks, rotation, and live SSE progress streaming.
- **Deterministic Image Quality Assessment:** Validates format, file size, decompression limits, resolution, sharpness (Laplacian variance), illumination, contrast, and compression before running inference.
- **Calibrated DenseNet-201 Inference:** Exact `square_pad_128_bicubic` (`224×224`) preprocessing, temperature scaling ($T = 1.6902$), and confidence abstention threshold ($\tau = 0.4505$) across 6 trained categories (`acral_lentiginous_melanoma`, `blue_finger`, `clubbing`, `healthy_nail`, `onychogryphosis`, `pitting`).
- **Interactive Grad-CAM Explainability:** Real gradient-based activation maps over `features.norm5` unpadded to original image coordinates, with Overlay, Before/After Compare Slider, Side-by-Side, Heatmap, Original, and Opacity controls.
- **Structured PDF Reports:** Downloadable ReportLab PDF screening reports including original photo, Grad-CAM overlay, calibrated class distribution, and quality metrics.
- **Multi-Role Workspaces:** Guest (ephemeral screening), Registered User (`/dashboard`, `/history`, `/compare`, `/profile`), Clinical Reviewer (`/reviewer` for explicitly shared screenings), and Administrator (`/admin` for health, model registry activation/rollback, users, and audit logs).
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
