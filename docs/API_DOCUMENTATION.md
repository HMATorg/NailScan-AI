# REST API Documentation (`/api/v1`)

Interactive OpenAPI specification is served live at `GET /api/v1/docs` and `GET /api/v1/openapi.json`.

## Authentication
| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/v1/auth/register` | Create user account (Argon2id hash), issue HttpOnly access/refresh cookies + JWT |
| `POST` | `/api/v1/auth/login` | Authenticate user and rotate refresh session |
| `POST` | `/api/v1/auth/logout` | Revoke refresh session and clear auth cookies |
| `POST` | `/api/v1/auth/refresh` | Rotate refresh token and issue new access token |
| `POST` | `/api/v1/auth/password/reset` | Queue password reset (enumeration-safe response) |
| `GET` | `/api/v1/auth/me` | Retrieve current authenticated user profile and roles |
| `PATCH` | `/api/v1/auth/me` | Update display name and privacy preferences |

## Screenings, Results, Media & Reports
| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/v1/screenings` | Create screening session with consent & `Idempotency-Key` |
| `GET` | `/api/v1/screenings` | Paginated owner-scoped screening history (search, category, status, date filters) |
| `GET` | `/api/v1/screenings/{id}` | Retrieve full screening detail (ownership/reviewer verified) |
| `DELETE` | `/api/v1/screenings/{id}` | Permanently delete screening and stored images/heatmaps/PDFs |
| `PATCH` | `/api/v1/screenings/{id}/share` | Toggle explicit participant sharing for clinical review |
| `POST` | `/api/v1/screenings/{id}/image` | Upload image, run quality engine, strip EXIF, store privately |
| `POST` | `/api/v1/screenings/{id}/analyze` | Execute real DenseNet-201 inference + temperature calibration + Grad-CAM |
| `GET` | `/api/v1/screenings/{id}/status` | Polling fallback for real lifecycle status & events |
| `GET` | `/api/v1/screenings/{id}/events` | Server-Sent Events (SSE) real-time stage stream |
| `POST` | `/api/v1/screenings/{id}/cancel` | Cancel in-flight analysis |
| `GET` | `/api/v1/screenings/{id}/predictions` | Ranked calibrated probabilities |
| `GET` | `/api/v1/screenings/{id}/quality` | Structured quality assessment breakdown |
| `GET/POST` | `/api/v1/screenings/{id}/explanation` | Retrieve or regenerate Grad-CAM explanation |
| `GET` | `/api/v1/screenings/{id}/media/{kind}` | Ownership-verified streaming of `original`, `heatmap`, or `overlay` |
| `POST/GET` | `/api/v1/screenings/{id}/report` | Generate or download branded PDF screening report |

## Models, Reviewer, Admin & System
| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/v1/models/active` | Active model architecture, version, SHA-256, calibration params |
| `GET` | `/api/v1/models/classes` | Model classes with curated educational summaries |
| `GET` | `/api/v1/models/evaluation` | Exported training, validation, and internal test evaluation metrics |
| `GET` | `/api/v1/models/evaluation/artifacts/{name}` | Exported `confusion_matrix.png` or `gradcam_gallery.png` |
| `GET` | `/api/v1/reviewer/screenings` | List explicitly shared screenings for authorized reviewers |
| `POST` | `/api/v1/reviewer/screenings/{id}/review` | Submit reviewer agreement (`AGREE`/`DISAGREE`/`UNCERTAIN`) and notes |
| `GET` | `/api/v1/reviewer/history` | Reviewer's submitted review history |
| `GET` | `/api/v1/admin/users` | List users and roles (Admin only) |
| `PATCH` | `/api/v1/admin/users/{id}/role` | Assign role to user (Admin only) |
| `PATCH` | `/api/v1/admin/users/{id}/status` | Activate/suspend account (Admin only) |
| `GET` | `/api/v1/admin/models` | List registered prevalidated model versions |
| `POST` | `/api/v1/admin/models/{id}/activate` | Activate or roll back trusted model version |
| `GET` | `/api/v1/admin/analytics` | Aggregate operational metrics (no private image exposure) |
| `GET` | `/api/v1/admin/audit-logs` | Security and operational audit trail |
| `GET/PATCH` | `/api/v1/admin/settings` | Manage retention and guest screening settings |
| `GET` | `/api/v1/health/live` | Liveness probe |
| `GET` | `/api/v1/health/ready` | Readiness probe (DB + model runtime) |
| `GET` | `/api/v1/version` | Application and active model version |

## Phase II — Multi-Agent Workflows, Knowledge & Agent Operations
| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/v1/screenings/{id}/workflow/start` | Start idempotent 7-agent orchestrated workflow (with optional symptoms) |
| `GET` | `/api/v1/screenings/{id}/workflow` | Retrieve latest workflow run, checkpoint state, and agent executions |
| `GET` | `/api/v1/screenings/{id}/workflow/agents` | List per-agent execution records, durations, warnings, and errors |
| `GET` | `/api/v1/screenings/{id}/workflow/events` | Sequenced SSE stream supporting `Last-Event-ID` replay |
| `POST` | `/api/v1/screenings/{id}/workflow/cancel` | Request cancellation of an active workflow |
| `POST` | `/api/v1/screenings/{id}/workflow/retry` | Resume unfinished agents from the last persisted checkpoint |
| `GET` | `/api/v1/screenings/{id}/agents/{quality\|classification\|explainability\|knowledge\|guidance\|report}` | Retrieve individual typed agent output |
| `GET` | `/api/v1/screenings/{id}/report/json` | Download structured v2.0 machine-readable JSON screening report |
| `GET` | `/api/v1/knowledge/conditions` | List approved curated condition knowledge entries |
| `GET` | `/api/v1/knowledge/conditions/{id}` | Retrieve condition knowledge by ID or model class label |
| `GET` | `/api/v1/knowledge/sources` | List approved authoritative medical knowledge sources |
| `GET` | `/api/v1/admin/agents` | List all 7 registered agents and capabilities (Admin only) |
| `GET` | `/api/v1/admin/agents/health` | Live health check summary for A01–A07 (Admin only) |
| `GET` | `/api/v1/admin/workflows` | List workflow runs with status filtering (Admin only) |
| `GET` | `/api/v1/admin/workflows/{id}` | Inspect workflow execution detail (Admin only) |
| `GET` | `/api/v1/admin/agent-metrics` | Aggregated workflow counts, per-agent success rates, avg/p50/p95 latencies |
| `GET/POST` | `/api/v1/admin/knowledge/sources` | Inspect or ingest medical knowledge sources with audit logging |
| `GET/PATCH` | `/api/v1/admin/screening-rules` | Inspect or update screening rule approval status and activation |
