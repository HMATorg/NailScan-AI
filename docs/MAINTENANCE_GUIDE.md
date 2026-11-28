# Maintenance & Operations Guide

## Routine Checks
1. **Health Probes:** Monitor `GET /api/v1/health/live` (process liveness) and `GET /api/v1/health/ready` (DB + PyTorch model readiness).
2. **Artifact Integrity:** Re-run `python scripts/verify_artifacts.py` after any host or dependency upgrade to verify strict checkpoint loading, probability normalization, and Grad-CAM alignment.
3. **Dependency Security:** Periodically run `uv lock --upgrade` (backend) and `npm audit` (frontend) in a staging branch and execute the full test suite before promoting.
4. **Storage & Retention:** Ephemeral guest screenings include `retention_expiry` timestamps; schedule a daily cleanup cron job in production to purge expired guest records and orphaned storage objects.
5. **Database Backups:** Schedule daily `pg_dump` snapshots and test quarterly restores against a staging PostgreSQL instance.
