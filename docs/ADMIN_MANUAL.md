# NailScan-AI Administrator & Reviewer Manual

## Clinical Reviewer Workflow (`/reviewer`)
- Sign in with an account assigned the `reviewer` role.
- View **only** screenings where participants explicitly enabled `Share for Review`.
- Click **Inspect Image & Grad-CAM** to view the photograph, quality breakdown, calibrated probabilities, and Grad-CAM explanation.
- Click **Record Review** to record agreement (`AGREE`, `DISAGREE`, or `UNCERTAIN`) and detailed review notes.

## Administrator Console (`/admin`)
- **Health & Analytics:** Monitor database connectivity, active model runtime, device (`cpu`/`cuda`), user counts, completed/uncertain screening counts, and mean inference latency. Private participant images are never exposed.
- **Model Registry:** Inspect SHA-256 verified prevalidated artifacts (`densenet201`, `efficientnetv2_s`, `resnet50`). Click **Activate Version** to switch active models or roll back to the previous version. Arbitrary user checkpoint uploads are prohibited.
- **User Management:** Inspect registered accounts, roles, and account status.
- **Audit Logs:** Review timestamped security and operational events (`auth.login`, `screening.created`, `screening.deleted`, `reviewer.submitted_review`, `admin.model_activated`, etc.).
