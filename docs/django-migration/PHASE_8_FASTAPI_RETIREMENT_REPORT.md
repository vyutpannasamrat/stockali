# Phase 8 FastAPI Retirement Report

## Active Runtime Retired
- Removed the `backend` (`stockali_backend`, port `8000`, `uvicorn app.main:app`) service from `docker-compose.yml` and terminated/removed the running `stockali_backend` container (`--remove-orphans`).
- Removed `http://localhost:8000` fallbacks from `frontend/src/lib/api.ts`, `frontend/next.config.mjs`, and `frontend/src/test/smoke.test.ts`.

## Preserved Historical, ML, and Big Data Modules
Per Phase 8 rules ("Do not delete historical migration records or important audit documentation. Do not remove Python modules used by ML, Spark, Celery or shared business logic"):
- Retained `backend/app/ml/`, `backend/app/lakehouse/`, `backend/app/streaming/`, `backend/app/scripts/`, and `database/migrations/` (Alembic `0011` history) on disk as non-active ML/Big Data/historical reference modules.
- Retained `docker-compose.prod.yml` and `qa/` historical FastAPI references as archival/QA-lab configs while `docker-compose.yml` and `docker-compose.django.prod.yml` run Django exclusively.
