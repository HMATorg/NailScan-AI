# NailScan-AI — Explainable Intelligent Nail Disease Screening Platform

> **Research Prototype Only — Not a Clinical Diagnostic Device.**  
> NailScan-AI is an explainable deep-learning healthcare research application. Internal dataset metrics do not represent externally validated clinical accuracy. Always consult a qualified healthcare professional or dermatologist for medical evaluation.

## Overview

NailScan-AI transforms the trained **DenseNet-201** (`nailscan_persistent_v4`) model into a full-stack, real-time, explainable nail screening web platform with:

- **Mobile-first real-time screening:** Live `getUserMedia` camera capture with alignment guide, drag-and-drop upload, local preview feedback, rotation, and informed consent.
- **Deterministic Image Quality Assessment:** Validates file integrity, decompression limits, resolution, sharpness (Laplacian variance), exposure, contrast, and compression before inference.
- **Exact Trained Model Inference:** Loads `artifacts/models/champion_cnn.pth` (`densenet201`, SHA-256 verified, `weights_only=True`, `strict=True`) with frozen `square_pad_128_bicubic` preprocessing, temperature scaling (`T = 1.6902`), and abstention thresholding (`0.4505`).
- **Real Grad-CAM Visual Explanations:** Isolated gradient-enabled execution over `features.norm5` with exact letterbox unpadding back to original image dimensions, interactive opacity slider, before/after comparison slider, and side-by-side mode.
- **Structured PDF Screening Reports:** Branded ReportLab PDFs containing original photo, Grad-CAM overlay, calibrated class distribution, quality checks, model version, and mandatory research-use disclaimer.
- **Role-Based Access Control (RBAC):** Guest (ephemeral), Registered User (history, comparison, PDF reports, privacy preferences, deletion), Clinical Reviewer (explicitly shared screenings only), and Administrator (health, trusted model registry activation/rollback, aggregate analytics, audit logs).
- **Research Evaluation Dashboard:** Displays actual exported training/validation/internal-test metrics, architecture benchmark, loss curves, per-class precision/recall/F1, and confusion matrix without fabricating unavailable external validation data.

## Quick Start

### 1. Install and Verify Model Artifacts
```bash
python scripts/install_artifacts.py
```
This verifies the SHA-256 checksum of `nailscan_persistent_v4.zip`, rejects unsafe paths/symlinks, extracts weights into `artifacts/models/` and evaluation data into `artifacts/evaluation/`, and writes `docs/ARTIFACT_INVENTORY.json`.

### 2. Run with Docker Compose (Recommended)
```bash
cp .env.example .env
docker compose up --build
```
- Web UI: `http://localhost:3000` (or via Nginx reverse proxy at `http://localhost:8080`)
- FastAPI Docs: `http://localhost:8000/api/v1/docs`
- GPU Profile: `docker compose -f docker-compose.yml -f docker-compose.gpu.yml up --build`

### 3. Local Development (Without Docker)
**Backend (FastAPI):**
```bash
cd apps/api
uv sync --python 3.13
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```
**Frontend (Next.js):**
```bash
cd apps/web
npm install
npm run dev
```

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
- [Master Backlog](docs/MASTER_BACKLOG.md) | [Implementation Status](docs/IMPLEMENTATION_STATUS.md) | [Final Handoff](docs/FINAL_HANDOFF.md)
