# Phase 8 Django Cutover Report

**Date:** 2026-12-09  
**Status:** COMPLETED (Django 5.1.4 + DRF 3.15.2 is the Sole Active Backend)  

## Pre-Cutover Acceptance Gates Verified
- **Phases 2–7 Passed:** `134/134` business APIs migrated, `40/40` ORM models aligned (`managed = True`, `0` unmapped columns, `0` nullability diffs), `core.0001_initial` applied cleanly, `check --deploy` `0` issues, `72/72` `ModelExperiment` parity, Kafka/Spark/MinIO/Celery operational, `docker-compose.django.prod.yml` validated.

## Cutover Execution & Live Verification
1. Updated `docker-compose.yml`:
   - Removed the `backend` (FastAPI) service from active runtime.
   - Switched `frontend` (`:3000`) `NEXT_PUBLIC_API_URL` to `http://localhost:8002` with `depends_on: django_backend (service_healthy)`.
2. Updated `frontend/src/lib/api.ts`, `frontend/next.config.mjs`, and `frontend/src/test/smoke.test.ts` default fallbacks from `http://localhost:8000` to `http://localhost:8002`.
3. Recreated stack via `docker compose --profile lakehouse --profile streaming --profile spark up -d --remove-orphans`:
   - `stockali_backend` stopped and removed.
   - `stockali_django_backend` (`Up (healthy)`), `stockali_celery_worker` (`Up (healthy)`), `stockali_frontend` (`Up`), `stockali_db`, `stockali_redis`, `stockali_kafka`, `stockali_apicurio`, `stockali_minio`, `stockali_spark` all operational.
4. **Post-Cutover Validation:**
   - **Django pytest:** **20 / 20 PASSED** (`13.59s`)
   - **Frontend Vitest:** **4 files / 16 tests PASSED** (`5.00s`)
   - **Playwright E2E (`http://localhost:3000` → `http://localhost:8002`):** **5 / 5 PASSED** (`42.0s`)
   - **DB Checksums (`pre_phase3_checksums.json` vs `final_phase8_checksums.json`):** **`FC: no differences encountered`** across all 40 tables.
