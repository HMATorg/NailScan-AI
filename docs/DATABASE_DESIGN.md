# Database Design & Entity-Relationship Diagram

NailScan-AI uses normalized relational tables with UUID primary keys, foreign-key cascades, and composite indexes. Production deployments use PostgreSQL (`asyncpg` + Alembic migrations); local standalone tests support `sqlite+aiosqlite`. Large binaries (images, heatmaps, PDFs) are never stored in PostgreSQL—only their randomized storage keys and SHA-256 checksums are persisted.

## Entity-Relationship Diagram

```mermaid
erDiagram
    USERS ||--o{ USER_ROLES : has
    ROLES ||--o{ USER_ROLES : assigned
    ROLES ||--o{ ROLE_PERMISSIONS : grants
    PERMISSIONS ||--o{ ROLE_PERMISSIONS : defines
    USERS ||--o{ SESSIONS : maintains
    USERS ||--o{ CONSENT_RECORDS : records
    USERS ||--o{ SCREENINGS : owns
    MODEL_VERSIONS ||--o{ SCREENINGS : evaluated_by
    SCREENINGS ||--o{ SCREENING_PREDICTIONS : contains
    SCREENINGS ||--o{ SCREENING_IMAGES : stores
    SCREENINGS ||--o| QUALITY_ASSESSMENTS : assessed_by
    SCREENINGS ||--o| EXPLAINABILITY_RESULTS : explained_by
    SCREENINGS ||--o{ REPORTS : generates
    SCREENINGS ||--o{ SCREENING_EVENTS : emits
    SCREENINGS ||--o{ PROCESSING_JOBS : executes
    SCREENINGS ||--o{ REVIEWER_ASSIGNMENTS : reviewed_in
    USERS ||--o{ REVIEWER_ASSIGNMENTS : reviews
```

## Migrations
- Alembic configuration: `apps/api/alembic.ini`, `apps/api/migrations/env.py`
- `0001_initial_schema.py`: Core Phase I tables (`users`, `roles`, `permissions`, `user_roles`, `role_permissions`, `sessions`, `consent_records`, `model_versions`, `screenings`, `screening_predictions`, `screening_images`, `quality_assessments`, `explainability_results`, `reports`, `reviewer_assignments`, `screening_events`, `processing_jobs`, `audit_logs`, `application_settings`).
- `0002_multi_agent_schema.py`: Backward-compatible additive Phase II tables (`agent_definitions`, `agent_workflow_runs`, `agent_executions`, `agent_events`, `workflow_checkpoints`, `knowledge_sources`, `knowledge_conditions`, `knowledge_chunks`, `screening_rules`, `screening_guidance`). See [MULTI_AGENT_ARCHITECTURE.md](agentic/MULTI_AGENT_ARCHITECTURE.md) for the Phase II ERD.
- Bootstrap seeding (`apps/api/app/database/seed.py`) populates roles, permissions, default settings, prevalidated model versions, all 7 agent definitions, curated medical knowledge sources/conditions/chunks, and versioned screening rules.
