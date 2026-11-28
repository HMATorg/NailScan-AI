# Software Requirements Specification (SRS)

## 1. Purpose & Scope
NailScan-AI is a web-based research platform for AI-assisted nail condition screening, explainable Grad-CAM visualization, calibrated confidence reporting, and research evaluation. It is **not** an autonomous medical diagnostic system.

## 2. Functional Requirements
- **FR-01 Artifact Integrity:** Verify `nailscan_persistent_v4.zip` SHA-256 checksum, reject unsafe paths/symlinks, and load checkpoints strictly with `weights_only=True`.
- **FR-02 Capture & Upload:** Support mobile `getUserMedia` rear/front camera capture with alignment guide, desktop drag-and-drop upload, preview rotation, retake, and informed consent.
- **FR-03 Image Quality Engine:** Validate file size, format, decompression limits, dimensions, Laplacian blur variance, illumination, contrast, and compression with `ACCEPTED`/`WARNING`/`REJECTED` outcomes.
- **FR-04 Calibrated Inference:** Apply frozen `square_pad_128_bicubic` preprocessing, DenseNet-201 forward pass, temperature scaling ($T = 1.6902$), and abstention thresholding ($\tau = 0.4505$).
- **FR-05 Grad-CAM Explainability:** Run separate gradient-enabled backpropagation over `features.norm5`, unpad letterboxed coordinates to original resolution, and provide interactive opacity, slider, and side-by-side controls.
- **FR-06 Real-Time Progress:** Persist stage transitions and stream via SSE with polling fallback and cancellation.
- **FR-07 Screening History & PDF Reports:** Provide owner-scoped history search/filter/compare/delete and ReportLab PDF reports labeled "AI-Assisted Nail Screening Report — Research Use".
- **FR-08 Research, Reviewer & Admin Governance:** Display actual exported evaluation metrics, enable explicit-share clinical review notes, and provide admin health, model registry activation/rollback, user management, and audit logs.

## 3. Non-Functional Requirements
- **Security:** Argon2id password hashing, HttpOnly cookies, RBAC, strict ownership checks, EXIF stripping, CSP/security headers, rate limiting.
- **Accessibility:** WCAG 2.2 AA contrast, keyboard navigation, visible focus states, semantic HTML, `prefers-reduced-motion` support, Light and Dark themes.
- **Performance:** Sub-second CPU end-to-end screening latency on 640×480 images (measured p50: quality 10.1 ms, inference 170.7 ms, Grad-CAM 742.1 ms).
