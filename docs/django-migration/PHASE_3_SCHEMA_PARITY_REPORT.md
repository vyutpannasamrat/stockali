# Phase 3 Schema Parity Report

## Physical Database Metadata (`stockali_db`)
- **Engine:** PostgreSQL 16.9 (`Debian 16.9-1.pgdg110+1`)
- **Extensions:** `postgis` (3.5.2), `postgis_tiger_geocoder` (3.5.2), `postgis_topology` (3.5.2), `fuzzystrmatch` (1.2), `plpgsql` (1.0)
- **Application Tables:** `40` (`427` columns total)
- **Constraints:** `128` (`42` PK, `55` FK, `21` CHECK, `10` UNIQUE)
- **Indexes:** `118`
- **PostGIS Geography Columns:** `stores.location` (`Point`, SRID `4326`), `india_localities.centroid` (`Point`, SRID `4326`)
- **PostGIS Geometry Columns (TIGER):** `12` system geometry tables (SRID `4269`) — left unmanaged
- **Triggers / Matviews / Custom Functions / Sequences:** `0` custom triggers, `0` materialized views, `0` user-defined functions, `0` sequences (UUIDv4 PKs across all 40 tables)
- **System Views:** `geography_columns`, `geometry_columns`

## Django ORM Parity (`backend_django/core/models.py`)
- **Initial Drift Found (Pre-Transition):** `48` unmapped PostgreSQL columns and `19` nullability mismatches.
- **Post-Transition Parity:**
  - `unmapped_cols_count`: **0**
  - `null_diffs_count`: **0**
  - `missing_tables`: **0**
  - `extra_tables`: **0**
  - `managed`: **`True`** on all 40 application models
  - `makemigrations --check --dry-run`: **`No changes detected`**

See `DATABASE_MAPPING.csv` for per-table column, constraint, index, and PostGIS status.
