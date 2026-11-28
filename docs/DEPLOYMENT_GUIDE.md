# Deployment Guide

## Prerequisites
- Python 3.11–3.13 + `uv` (for local backend)
- Node.js 22+ (for local frontend)
- Docker & Docker Compose v2 (for containerized deployment)
- Trained artifact archive: `nailscan_persistent_v4.zip` (+ `.sha256`)

## Step 1: Install Verified Model Artifacts
```bash
python scripts/install_artifacts.py
```
Artifacts are extracted into `artifacts/models/`, `artifacts/evaluation/`, and `artifacts/manifests/` and mounted read-only (`:ro`) into the API container.

## Step 2: Configure Environment Variables
```bash
cp .env.example .env
```
In production, set:
- `APP_ENV=production`
- `SECRET_KEY=<64-char cryptographically random hex string>`
- `COOKIE_SECURE=true`
- Strong PostgreSQL and MinIO/S3 credentials
- `CORS_ORIGINS=https://your-domain.example`

## Step 3: CPU-Only Docker Deployment
```bash
docker compose up --build
```
Services started: `postgres`, `minio`, `valkey`, `api` (`:8000`), `web` (`:3000`), and `proxy` (`:8080`).

## Step 4: NVIDIA GPU Docker Deployment
Requires NVIDIA Container Toolkit on the host:
```bash
docker compose -f docker-compose.yml -f docker-compose.gpu.yml up --build
```

## Database Migrations & Backups
- **Run Alembic migrations:** `cd apps/api && uv run alembic upgrade head`
- **PostgreSQL backup:** `docker exec nailscan-postgres pg_dump -U nailscan nailscan > backup_$(date +%Y%m%d).sql`
- **PostgreSQL restore:** `cat backup.sql | docker exec -i nailscan-postgres psql -U nailscan nailscan`
