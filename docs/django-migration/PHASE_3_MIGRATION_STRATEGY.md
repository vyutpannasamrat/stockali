# Phase 3 Migration Strategy

## Ownership Transition Design
1. **Single Authoritative Schema Owner:** Django (`backend_django/core/migrations/`) is now the authoritative schema migration system. Alembic (`0011`) is frozen (not deleted yet) and must not be used to apply new DDL.
2. **Model Boundary:**
   - All **40** application tables are `managed = True` in `backend_django/core/models.py`.
   - PostGIS system tables (`spatial_ref_sys`, TIGER geometry tables) and `alembic_version` remain unmanaged by Django.
3. **Baseline Migration (`0001_initial.py`):**
   - Instead of keeping `managed = False` indefinitely or using `SeparateDatabaseAndState` with partial models, all 40 models were aligned 1:1 with the physical PostgreSQL schema (`0` unmapped columns, `0` nullability diffs) and `0001_initial.py` was generated via `makemigrations core`.
   - On **fresh databases**, `python manage.py migrate` runs `0001_initial.py` directly after `CREATE EXTENSION postgis;`.
   - On **existing databases** (like `stockali` with Alembic `0011`), `python manage.py migrate --fake-initial` records `core.0001_initial` in `django_migrations` without altering existing tables or data.
4. **Future Schema Changes:**
   - All future DDL changes must be authored via `core/models.py` + `python manage.py makemigrations core` and applied via `python manage.py migrate`.
