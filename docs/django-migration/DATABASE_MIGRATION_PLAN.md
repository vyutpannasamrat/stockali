# STOCKALI — Database Migration & Rollback Plan

## 1. Schema Preservation (`managed = False` Strategy)
- All `40` PostgreSQL + PostGIS tables remain owned by the existing PostgreSQL database (`Alembic 0011`).
- Django models in `backend_django/core/models.py` declare `managed = False` and exact `db_table` names so `makemigrations` / `migrate` never drop, recreate, or alter existing tables or sequences.

## 2. Backup & Rollback Procedure
- **Pre-Cutover Backup:** `docker compose exec -T db pg_dump -U stockali -Fc stockali > backups/pre_django_cutover.dump`
- **Rollback:** Point `NEXT_PUBLIC_API_URL` / reverse proxy back to FastAPI (`backend:8000`); restore via `pg_restore` only if data corruption occurred (zero schema changes made by Django).
