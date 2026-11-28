# Threat Model (STRIDE)

| Threat Category | Attack Vector | Mitigation Implemented | Residual Risk / Operational Action |
|---|---|---|---|
| **Spoofing** | Credential stuffing / weak password hashes | Argon2id hashing, rotated refresh tokens, HttpOnly cookies, rate limiting | Configure Redis/Valkey distributed rate limiter & MFA for clinical production |
| **Tampering** | Malicious pickle payload in `.pth` checkpoint | `torch.load(..., weights_only=True)`, SHA-256 verification, read-only mount, no user checkpoint uploads | Enforce signed container images & CI SBOM verification |
| **Repudiation** | Disputed model activation, deletion, or review actions | Append-only `audit_logs` capturing actor, timestamp, action, resource ID, IP | Ship audit logs to immutable SIEM in production |
| **Information Disclosure** | IDOR access to another user's nail photos or PDFs | Strict ownership verification on all `/screenings/{id}*` endpoints (verified by E2E 403 tests) | Enforce TLS 1.3 and bucket-level SSE-KMS encryption |
| **Information Disclosure** | EXIF GPS / camera metadata leakage | Automatic EXIF stripping via PIL re-encoding on upload | Inform users not to include identifying tattoos/background items |
| **Denial of Service** | Decompression bombs or concurrent Grad-CAM OOM | 10 MB upload limit, 40 MP PIL pixel cap, `asyncio.Semaphore` concurrency bounds, timeouts | Deploy autoscaling worker pool + WAF in production |
| **Elevation of Privilege** | Regular user accessing `/admin/*` or `/reviewer/*` | Server-side `require_roles(...)` dependency on every protected router | Periodic RBAC access reviews |
