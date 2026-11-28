# Phase II — Baseline System Audit

**Audit Date:** 2026-11-28  
**Git HEAD:** `f023f06` (`main` branch, pushed to `HMATorg/NailScan-AI`)  
**Objective:** Establish the verified Phase I implementation baseline prior to Phase II Multi-Agent Intelligence integration.

## 1. Verified Existing Capabilities (Reused via Adapters)
- **Trained Model Artifacts (`artifacts/models/`):**
  - Champion: `champion_cnn.pth` (`densenet201`, 18,104,454 params, SHA-256 `c01a95cdd0f1a643...`, strict-loaded with `weights_only=True`).
  - Candidates: `efficientnetv2_s_best.pth` (`tf_efficientnetv2_s.in21k_ft_in1k`) and `resnet50_best.pth` (`resnet50`).
  - Exact frozen preprocessing: `square_pad_128_bicubic` (224×224), ImageNet mean/std, temperature scaling `T = 1.6901872158050537`, abstention threshold `0.4505201280117035`, 6 classes in `class_mapping.json`.
- **Image Quality Engine (`apps/api/app/modules/quality/service.py`):** Deterministic OpenCV/PIL checks (file size, decompression bomb protection, JPEG/PNG/WebP integrity, EXIF orientation, dimensions, Laplacian blur, brightness, contrast, compression). Returns `ACCEPTED`/`WARNING`/`REJECTED` and `nail_presence_validated=False`.
- **Inference Engine (`apps/api/app/modules/inference/engine.py`):** Singleton `timm` runtime with warm-up, CPU/GPU selection, `asyncio.Semaphore` concurrency control, probability sum validation.
- **Grad-CAM Engine (`apps/api/app/modules/explainability/gradcam.py`):** Separate `torch.enable_grad()` context over `features.norm5` (DenseNet-201), `layer4` (ResNet-50), `conv_head` (EfficientNetV2-S) with exact letterbox unpadding to `(orig_w, orig_h)`.
- **Storage & Reports:** Private S3/local `StorageService` with EXIF stripping and randomized UUID keys; ReportLab PDF generator (`apps/api/app/modules/reports/generator.py`).
- **Database & Auth:** 16 normalized SQLAlchemy async tables, Alembic `0001_initial_schema`, Argon2id + JWT + HttpOnly cookies, 4 RBAC roles (`guest`, `user`, `reviewer`, `admin`), ownership verification, audit logging.
- **Frontend (`apps/web`):** Next.js 15 App Router, 21 functional routes, Light/Dark theme system, `getUserMedia` camera + upload scanner, interactive Grad-CAM viewer, Recharts research evaluation dashboard, reviewer & admin consoles.

## 2. Baseline Test Results
- Backend + Real-Model E2E (`apps/api/tests/test_end_to_end.py`): **3/3 PASSED**
- Frontend Vitest (`apps/web/tests/utils.test.ts`): **2/2 PASSED**
- Frontend TypeScript & Next.js build: **21/21 routes PASSED**
