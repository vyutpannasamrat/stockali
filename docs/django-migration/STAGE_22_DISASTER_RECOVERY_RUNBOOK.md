# STOCKALI — STAGE 22: DISASTER RECOVERY RUNBOOK

**Date:** 2026-12-09  
**Scope:** PostgreSQL/PostGIS, MinIO, Redis/Celery, Django, Next.js

---

## 1. Pre-Recovery Safety Rules

1. **Never** run `docker compose down -v` or delete persistent Docker volumes (`postgres_data`, `minio_data`) during an incident without an approved, verified backup.
2. Always restore to an isolated staging database (`stockali_stage22_dr_test` or similar) first to verify integrity before cutover.

---

## 2. PostgreSQL + PostGIS Recovery Procedure

1. Create target database inside `stockali_db`:
   ```powershell
   cmd /c docker compose exec -T db psql -U postgres -c "CREATE DATABASE stockali_restore;"
   ```
2. Restore custom-format dump:
   ```powershell
   cmd /c docker compose exec -T db pg_restore -U postgres -d stockali_restore --no-owner /backups/stockali_latest.dump
   ```
3. Validate PostGIS extension & critical table counts (`stores`, `products`, `store_products`):
   ```powershell
   cmd /c docker compose exec -T db psql -U postgres -d stockali_restore -c "SELECT count(*) FROM stores; SELECT count(*) FROM products; SELECT count(*) FROM store_products;"
   ```
4. Swap database / update `DATABASE_URL` or rename databases cleanly once verified.

---

## 3. MinIO & Application Recovery

1. Verify MinIO bucket availability via `stockali_minio_up == 1` on `GET /metrics`.
2. Restart Django & Celery workers cleanly after DB/Redis/MinIO recovery:
   ```powershell
   cmd /c docker compose up -d django_backend celery_worker frontend
   ```
3. Verify `GET http://localhost:8000/api/v1/health` returns `HTTP 200` with `database.connected: true` and `redis.connected: true`.
