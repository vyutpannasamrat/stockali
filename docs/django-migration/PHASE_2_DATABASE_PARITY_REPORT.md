# Phase 2 Database Parity Report

## Inspection Method
Read-only schema inspection executed inside `stockali_django_backend` against `stockali_db` (`PostgreSQL 16 + PostGIS 3.5`), comparing `information_schema.columns`, `pg_constraint`, `pg_indexes`, `geography_columns`, `geometry_columns`, `information_schema.sequences`, and `alembic_version` against `backend_django/core/models.py`.

## Key Findings
- **Alembic History:** Preserved untouched at revision `0011`.
- **Table Coverage:** `40 / 40` application tables mapped in `core/models.py` (`managed = False`). `MISSING_TABLES: []`, `EXTRA_TABLES: []`.
- **PostGIS Spatial Columns:**
  - `stores.location`: `geography(Point, 4326)`
  - `india_localities.centroid`: `geography(Point, 4326)`
  - `12` TIGER/PostGIS geometry tables in `geometry_columns` (`SRID 4269`) untouched.
- **Constraints & Indexes:** `128` PostgreSQL constraints (`21` check, `42` primary key, `55` foreign key, `10` unique) and `118` indexes intact. `0` sequences (UUID primary keys across all tables).
- **Schema Drift Identified (Non-Blocking under `managed = False`, Action Required for Phase 3):**
  - **48 unmapped PostgreSQL columns** exist in `stockali_db` that are not yet declared as fields on the corresponding `core/models.py` classes (e.g. `customer_profiles.phone`, `customer_profiles.email`, `customer_profiles.phone_verified`, `data_quality_checks.dataset`, `dead_letter_events.{partition,offset,event_key,schema_version,replayed}`, `discount_recommendations.expected_revenue`).
  - **19 nullability mismatches** between `information_schema.columns.is_nullable` and `django.db.models.Field.null` (e.g. `audit_logs.target_id`, `customer_events.product_id`, `model_experiments.wape`).

See `DATABASE_MAPPING.csv` for per-table counts.
