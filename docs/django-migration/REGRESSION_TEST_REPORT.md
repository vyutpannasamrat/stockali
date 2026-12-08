# STOCKALI — Regression Test & API Parity Report

- **Django Parity Suite (`docker compose exec django_backend pytest -v`):** **`2 passed, 0 failed`** (`3.51s`) covering `health` (PostgreSQL `16.9`, PostGIS `3.5`, Redis `connected: true`), `/django-admin/`, Auth/JWT, RBAC, Customer Portal, Retailer Portal, Admin Governance, Catalog, PostGIS Spatial Discovery, Inventory, Sales, Replenishment, Signals, Forecasts, GraphX Summary, and Spark Reconciliation.
- **Schema Parity Check:** `0` column mismatches across all `40/40` PostgreSQL tables (`MISMATCHES: 0 []`).
- **FastAPI Baseline Suite (`docker compose exec backend pytest tests/ -v`):** **`51 passed, 3 skipped, 0 failed`** (`209.03s`).
- **Frontend Checks:** `npx tsc --noEmit` (`0` errors), `npx vitest run` (`16/16` passed).
- **Route Coverage:** `54 / 138` FastAPI routes migrated & verified in `backend_django` (`84` routes remain on FastAPI `:8000` pending Stage B/C completion before cutover).
