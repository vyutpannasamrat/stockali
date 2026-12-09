# Phase 3 Rollback Runbook

## 1. Migration State Rollback (No Schema/Data Loss)
If `core.0001_initial` needs to be unrecorded in `django_migrations` (tested on `stockali_phase3_clone`):
```sh
docker compose exec django_backend python manage.py migrate core zero --fake --noinput
```
To re-establish the baseline after verification:
```sh
docker compose exec django_backend python manage.py migrate --fake-initial --noinput
```

## 2. Full Database Restore from Pre-Phase 3 Backup
If a destructive schema change ever occurred in future migrations:
1. Stop application writers (`backend`, `django_backend`, `celery_worker`).
2. Restore into a verification database or target DB using `pg_restore`:
   ```sh
   pg_restore -U stockali -d <target_db> --clean --if-exists --no-owner --no-acl stockali_pre_phase3.dump
   ```
3. Verify `alembic_version` (`0011`) and `record_checksums.py` parity before restarting services.

## 3. FastAPI Fallback
FastAPI (`stockali_backend` on `:8000`) and Alembic (`0011`) remain intact and operational until Phase 4 cutover.
