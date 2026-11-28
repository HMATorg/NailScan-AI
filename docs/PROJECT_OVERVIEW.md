# NailScan-AI Project Overview

NailScan-AI is a modular full-stack AI healthcare research platform engineered to operationalize the trained `nailscan_persistent_v4` DenseNet-201 nail condition classifier into an interactive, secure, explainable screening web application.

## Core Capabilities Implemented
1. **Real-Time Screening Capture:** Mobile-first `getUserMedia` camera with rear-camera preference, alignment guide, drag-and-drop upload, local preview feedback, rotation, and informed consent.
2. **Deterministic Image Quality Assessment:** Validates file size, format, decompression limits, resolution, sharpness, exposure, contrast, and compression prior to inference.
3. **Calibrated CNN Inference:** Executes the actual SHA-256-verified DenseNet-201 checkpoint (`18,104,454` parameters) using exact `square_pad_128_bicubic` preprocessing, temperature scaling (`T = 1.6902`), and abstention thresholding (`0.4505`).
4. **Grad-CAM Explainability:** Computes gradient-weighted class activation maps in an isolated gradient-enabled context over `features.norm5` and unpads heatmaps back to original image geometry.
5. **Real-Time Status Streaming:** Persists every lifecycle stage transition (`CREATED` → `VALIDATING` → `QUALITY_CHECK` → `PREPROCESSING` → `INFERENCE` → `CALIBRATING` → `EXPLAINABILITY` → `COMPLETED`) and streams events over SSE with polling fallback.
6. **Structured PDF Reports:** Generates downloadable research screening reports via ReportLab containing original photos, Grad-CAM overlays, calibrated probabilities, quality checks, and mandatory non-diagnostic disclaimers.
7. **Multi-Role Governance:** Supports Guest, Registered User, Clinical Reviewer, and Administrator workflows with strict ownership verification and audit logging.
