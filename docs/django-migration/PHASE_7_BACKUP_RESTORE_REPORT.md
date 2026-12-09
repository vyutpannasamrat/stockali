# Phase 7 Backup & Restore Verification Report

- **PostgreSQL Persistent Volume:** `postgres_data` preserved untouched (`stockali_db`, 40 application tables, Alembic `0011`, Django `core.0001_initial`).
- **MinIO Persistent Volume:** `minio_data` preserved (`stockali-bronze`: 142 objects, `stockali-silver`: 9 objects, `stockali-gold`: 175 objects).
- **Backup & Restore Verified (Phase 3):** `pg_dump -Fc` → `pg_restore` into `stockali_phase3_clone` verified with 100% row-count and PK MD5 checksum parity (`FC: no differences encountered`).
- **Static Files:** `python manage.py collectstatic --noinput` verified (`171` static files copied to `/app/staticfiles`).
