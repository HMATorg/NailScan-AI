# Automated Test Report

**Execution Date:** 2026-11-28  
**Overall Result:** **ALL AUTOMATED SUITES PASSED**

## 1. Model Artifact & Real Pipeline Verification (`scripts/verify_artifacts.py`)
- `nailscan_persistent_v4.zip` SHA-256: `f82b6527d8a06ab3cd5fe7f381c5fd09b9f57ccde2b790cc90417e05ff5a4738` (**VERIFIED**)
- `champion_cnn.pth` (`densenet201`, 18,104,454 params): **PASS** (`strict=True`, `weights_only=True`)
- `densenet201_best.pth` (`densenet201`, 18,104,454 params): **PASS**
- `efficientnetv2_s_best.pth` (`tf_efficientnetv2_s.in21k_ft_in1k`, 20,185,174 params): **PASS**
- `resnet50_best.pth` (`resnet50`, 23,520,326 params): **PASS**
- Real CPU Inference + Temperature Scaling (`sum(probs) = 1.000000`): **PASS** (`106 ms`)
- Real Grad-CAM (`features.norm5`, unpadded alignment): **PASS** (`557 ms`)

## 2. Backend, Real-Model & Multi-Agent E2E Suite (`apps/api/tests/`)
Command: `cd apps/api && uv run pytest -v`  
Result: **`7 passed in 11.43s`**

| Test Case | Coverage | Result |
|---|---|---|
| `test_quality_assessment_validation` | Corrupted bytes rejection, tiny image rejection, valid sharp image acceptance, `nail_presence_validated=False` | **PASSED** |
| `test_real_model_inference_and_gradcam_alignment` | Repeated inference determinism, probability sum = 1.0, 6-class output, non-square (`360×270`) Grad-CAM unpadding alignment | **PASSED** |
| `test_full_end_to_end_screening_security_and_reports` | Health live/ready, real research evaluation metrics, register/login, idempotency key deduplication, image upload + EXIF strip, real DenseNet-201 + Grad-CAM execution, unauthorized user `403 Forbidden` ownership check, original/overlay media streaming, real `%PDF` report generation, history listing, explicit review sharing + reviewer submission, admin aggregate analytics, permanent deletion (`404` after delete) | **PASSED** |
| `test_all_seven_agents_registered_and_healthy` | All 7 agents (`A01`–`A07`) registered in `AgentRegistry` and passing live health checks | **PASSED** |
| `test_knowledge_agent_retrieval_citations_and_safety` | Approved condition retrieval, verified HTTPS citations, unmapped `KNOWLEDGE_UNAVAILABLE`, uncertain `UNCERTAIN_SUPPRESSED`, prompt-injection sanitization | **PASSED** |
| `test_screening_agent_independent_symptom_safety_and_rules` | Rejected image + urgent symptoms escalation, healthy nail + bleeding safety guard, uncertain abstention | **PASSED** |
| `test_master_orchestrator_real_model_workflow_and_admin_ops` | Real DenseNet-201 7-agent workflow, parallel `A03 \|\| A04`, idempotency replay, JSON v2.0 + PDF reports, checkpoint retry recovery, quality-rejected conditional routing with urgent symptom escalation, all 6 `/admin/*` multi-agent observability endpoints | **PASSED** |

## 3. Frontend Checks (`apps/web`)
- `npm run typecheck` (`tsc --noEmit`): **PASSED** (0 errors)
- `npm run test` (`vitest run`): **PASSED** (`2 passed` in `tests/utils.test.ts`)
- `npm run build` (`next build`): **PASSED** (all 21 routes compiled and statically/dynamically generated cleanly)

## 4. Infrastructure Validation
- `docker compose config --quiet`: **PASSED** (exit code 0)
