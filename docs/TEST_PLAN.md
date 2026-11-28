# Test Plan

## Scope & Verification Strategy
1. **Artifact & Model Verification (`scripts/verify_artifacts.py`):**
   - ZIP CRC & SHA-256 verification.
   - Strict `weights_only=True` loading of all 4 `.pth` checkpoints (`champion_cnn.pth`, `densenet201_best.pth`, `efficientnetv2_s_best.pth`, `resnet50_best.pth`).
   - Output shape verification `(1, 6)`, probability sum = `1.0`, repeated inference determinism, and Grad-CAM spatial alignment.
2. **Backend & Real-Model E2E Integration (`apps/api/tests/test_end_to_end.py`):**
   - Quality engine rejection of corrupted and tiny images; acceptance of valid sharp images.
   - Full HTTP workflow: register, login, idempotent screening creation, image upload + EXIF stripping, real DenseNet-201 inference + Grad-CAM, media streaming, PDF report generation (`%PDF` verification), ownership enforcement (`403 Forbidden` for unauthorized users), explicit sharing + reviewer submission, admin analytics, and permanent deletion.
3. **Frontend Verification (`apps/web`):**
   - Strict TypeScript type checking (`tsc --noEmit`).
   - Vitest unit tests (`tests/utils.test.ts`).
   - Full Next.js 15 production build (`next build`) validating all 21 routes.
4. **Live Browser Verification:**
   - Start live FastAPI + Next.js servers and visually verify desktop & mobile layouts, light/dark themes, real screening submission, Grad-CAM viewer, and research dashboard.
