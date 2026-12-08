# STOCKALI — Rollback Runbook (FastAPI ↔ Django)

1. **Current State:** Safe parallel operation — FastAPI runs on `:8000` (`backend`), Django runs on `:8002` (`django_backend`), Redis on `:6379` (`redis`), Celery on `celery_worker`.
2. **If Cutover Is Reverted:** Keep `NEXT_PUBLIC_API_URL=http://localhost:8000` (or restore reverse proxy upstream to `backend:8000`) and run `docker compose stop django_backend celery_worker`.
3. **Database:** No destructive schema changes were applied by Django (`managed = False` across all 40 tables; Alembic `0011` remains intact).
