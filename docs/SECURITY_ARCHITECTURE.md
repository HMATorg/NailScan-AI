# Security & Privacy Architecture

## Implemented Safeguards
1. **Password Security:** Passwords are hashed using **Argon2id** (`argon2-cffi`, time_cost=2, memory_cost=64 MiB, parallelism=2).
2. **Session & Token Management:** Short-lived JWT access tokens + rotated refresh tokens stored as SHA-256 hashes in `sessions`, delivered in `HttpOnly`, `SameSite=Lax` cookies (`Secure=True` in production).
3. **Role-Based Access Control (RBAC) & Ownership Enforcement:** Every screening, media asset, and PDF report enforces strict ownership verification (`owner_id` or `guest_session_hash`). UUID knowledge alone never grants access (verified by automated 403 test). Clinical reviewers can inspect only screenings where the participant explicitly enabled `shared_for_review`. Administrators cannot browse private participant images.
4. **Image Privacy & Upload Hardening:**
   - Upload size capped at 10 MB; Pillow decompression bomb limit set to 40 MP.
   - Strict file format verification (JPEG, PNG, WebP only).
   - EXIF metadata (GPS, camera serial, timestamps) is stripped by re-encoding every stored copy.
   - Randomized UUID storage keys inside private object storage; zero transmission to external AI or analytics APIs.
5. **Safe Model Loading:** Checkpoints are loaded exclusively from the trusted read-only `artifacts/models/` mount after SHA-256 verification using `torch.load(..., weights_only=True)`. Arbitrary user uploads can never become executable model checkpoints.
6. **HTTP Security Headers & Rate Limiting:** Middleware applies `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy`, Content Security Policy (CSP), strict CORS allowlist, and per-IP sliding-window rate limiting.
7. **Structured Log Redaction & Audit Trail:** `structlog` automatically redacts passwords, tokens, cookies, and image bytes; security-critical events are persisted to `audit_logs`.

## Compliance & Regulatory Disclosure
Technical security controls do **not** establish HIPAA, GDPR, FDA SaMD, or CE-MDR compliance. Production healthcare deployments require legal counsel, Business Associate Agreements (BAAs), Data Protection Impact Assessments (DPIAs), TLS termination with valid certificates, KMS-backed encryption at rest, and clinical/regulatory authorization.
