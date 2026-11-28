# NailScan-AI — Final Engineering Handoff

## 1. Executive Summary
NailScan-AI has been engineered end-to-end as a production-oriented, explainable AI nail disease screening research platform backed by the **actual trained DenseNet-201 champion checkpoint** (`nailscan_persistent_v4.zip`, SHA-256 verified). No mock predictions, fabricated metrics, or placeholder routes exist in production workflows.

## 2. Actual Model Integration Summary
- **Champion Model:** `densenet201` (`artifacts/models/champion_cnn.pth`, SHA-256 `c01a95cdd0f1a6431734e33dcd5f3f284dc0536ec0ec0a65b38440c13e33a46a`, 18,104,454 parameters, `timm 1.0.31`, `torch 2.14.1`).
- **Registered Candidate Models:** `efficientnetv2_s` (`tf_efficientnetv2_s.in21k_ft_in1k`, Val Macro F1 `0.9832`) and `resnet50` (`resnet50`, Val Macro F1 `0.9652`) — both verified and switchable via the Admin Model Registry.
- **Frozen Preprocessing:** `exif_transpose` → `RGB` → centered `(128,128,128)` square letterbox pad → `BICUBIC` resize to `224×224` → ImageNet normalization.
- **Calibration & Abstention:** Temperature scaling ($T = 1.6901872158050537$), confidence threshold $\tau = 0.4505201280117035$, outcomes `PREDICTION_AVAILABLE` / `UNCERTAIN_PREDICTION` / `IMAGE_QUALITY_REJECTED` / `ANALYSIS_FAILED`.
- **Grad-CAM:** Isolated `torch.enable_grad()` pass over `features.norm5` with exact letterbox unpadding back to original image dimensions.

## 3. Requirement Traceability Matrix

| Requirement Area | Implementation Files | Verification Evidence |
|---|---|---|
| Artifact Audit & Checksum | `scripts/install_artifacts.py`, `scripts/verify_artifacts.py`, `docs/MODEL_ARTIFACT_AUDIT.md` | SHA-256 match, 4/4 checkpoints strict-loaded |
| Image Quality Engine | `apps/api/app/modules/quality/service.py` | `test_quality_assessment_validation` PASSED |
| Calibrated Inference & Abstention | `apps/api/app/modules/inference/engine.py` | `test_real_model_inference_and_gradcam_alignment` PASSED |
| Real Grad-CAM & Unpadding | `apps/api/app/modules/explainability/gradcam.py` | Spatial alignment `(360,270)` verified in pytest |
| Auth, Argon2id, RBAC & Ownership | `apps/api/app/core/security.py`, `apps/api/app/api/v1/auth.py`, `apps/api/app/modules/auth/dependencies.py` | Unauthorized user `403` verified in E2E test |
| Screening Lifecycle & SSE | `apps/api/app/api/v1/screenings.py`, `apps/web/src/features/scanner/ScannerWorkspace.tsx` | Full lifecycle + idempotency verified in E2E test |
| PDF Screening Reports | `apps/api/app/modules/reports/generator.py` | Real `%PDF` download verified in E2E test |
| Research Evaluation Dashboard | `apps/api/app/modules/research/service.py`, `apps/web/src/app/research/page.tsx` | Reads actual CSV/JSON artifacts; external validation marked `Unavailable` |
| Reviewer & Admin Governance | `apps/api/app/api/v1/reviewer.py`, `apps/api/app/api/v1/admin.py`, `apps/web/src/app/reviewer/page.tsx`, `apps/web/src/app/admin/page.tsx` | Reviewer submission & admin analytics verified in E2E test |
| Design System & Accessibility | `packages/design-tokens/tokens.json`, `apps/web/src/styles/globals.css`, `apps/web/src/components/layout/Navbar.tsx` | Light/Dark themes, focus rings, skip link, 21 routes built |
| Docker & Migrations | `docker-compose.yml`, `docker-compose.gpu.yml`, `apps/api/migrations/` | `docker compose config --quiet` exited 0 |

## 4. Measured Performance Benchmarks (CPU-Only Host, 640×480 JPEG, n=10)
- **Image Quality Assessment:** p50 `10.1 ms` | p95 `14.7 ms` | p99 `16.9 ms`
- **DenseNet-201 Inference:** p50 `170.7 ms` | p95 `228.2 ms` | p99 `255.2 ms`
- **Grad-CAM (`features.norm5`):** p50 `742.1 ms` | p95 `906.8 ms` | p99 `946.8 ms`

## 5. Known Limitations & Outstanding External Blockers
1. **No Clinical Validation:** Internal test metrics ($n = 576$) reflect image-level splits with possible patient overlap; external clinical validation is unavailable.
2. **No Validated Nail Presence / OOD Detector:** Quality checks evaluate technical photo quality only; confidence thresholding does not guarantee OOD rejection.
3. **Host Hardware:** No NVIDIA GPU was present on the build host, so GPU Docker execution (`docker-compose.gpu.yml`) was configured and syntax-validated rather than benchmarked on CUDA hardware.
4. **Next.js Advisory:** `npm audit` noted `next@15.2.4` has a known advisory (`CVE-2025-66478`); upgrading to a patched Next.js 15.5.x release is recommended before public internet exposure.
5. **Regulatory Compliance:** Security controls do not confer HIPAA, GDPR, FDA SaMD, or CE-MDR certification.

## 6. Phase II Multi-Agent Upgrade & Final Readiness Assessment
NailScan-AI has been upgraded with a verified 7-agent hybrid multi-agent intelligence architecture (`A01`–`A07`), 10 additive database tables (`0002_multi_agent_schema.py`), curated citation-validated medical knowledge base, deterministic symptom-safety screening rules, parallel Explainability + Knowledge execution, persistent workflow checkpoints, and a 7-tab result workspace. See [Phase II Final Handoff](agentic/FINAL_HANDOFF.md) and [Phase II Traceability](agentic/REQUIREMENTS_TRACEABILITY.md) for full Phase II verification evidence (`7 passed` backend/multi-agent tests, `2 passed` frontend tests, 21/21 routes built).

**Status:** Research Prototype Deployment Ready (Local / Staging / Academic Evaluation). Not cleared for autonomous clinical diagnosis or unvalidated clinical deployment.
