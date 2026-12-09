# STOCKALI — Disaster Recovery Plan

## 1. Recovery Objectives
- **RPO (Recovery Point Objective):** <= 24 hours (daily automated `pg_dump -Fc` + MinIO bucket sync).
- **RTO (Recovery Time Objective):** <= 30 minutes on a replacement Docker host.

## 2. Backup Scope & Persistence
- **PostgreSQL (`postgres_data`):** Full custom-format dump (`pg_dump -U stockali -d stockali -Fc`) capturing all 40 application tables, PostGIS extensions/spatial columns, and `django_migrations`.
- **MinIO (`minio_data`):** `stockali-bronze`, `stockali-silver`, `stockali-gold` lakehouse parquet + private store verification documents.

## 3. Restore Verification Procedure
1. Provision PostgreSQL 16 + PostGIS 3.5 container.
2. Create target database and restore dump:
   ```sh
   pg_restore -U stockali -d stockali --clean --if-exists --no-owner --no-acl stockali_backup.dump
   ```
3. Verify `django_migrations` (`python manage.py showmigrations core`) and row-count/PK MD5 checksums.
4. Restart `django_backend`, `celery_worker`, `celery_beat`, and `frontend`.
