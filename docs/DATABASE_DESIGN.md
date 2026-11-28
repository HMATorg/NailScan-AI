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
- Initial schema revision: `apps/api/migrations/versions/0001_initial_schema.py`
- Bootstrap seeding (`apps/api/app/database/seed.py`) populates roles, permissions, default settings, and prevalidated model versions directly from `artifacts/models/`.
