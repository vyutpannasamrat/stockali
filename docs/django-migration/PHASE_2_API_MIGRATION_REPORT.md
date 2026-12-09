# Phase 2 API Migration Report

## Summary
All **134** non-documentation FastAPI operations (`2` operational/health, `3` auth/identity, `129` business APIs) plus `/openapi.json` have been implemented in `backend_django/` using Django 5.1.4 + DRF 3.15.2 while keeping FastAPI (`:8000`) and Next.js (`:3000`) untouched and operational.

## Newly Added / Updated Modules in Phase 2
- `backend_django/core/views_ds.py`: Data Science (`/api/v1/ds/abc-xyz`, `anomalies`, `discount-outcomes`, `eda-summary`, `inventory-health`) and Analytics (`analytics/admin/overview`, `analytics/dashboard`, `analytics/stockouts`).
- `backend_django/core/views_catalog.py` & `views.py`: `PUT`/`PATCH` support on `inventory/{store_id}/{product_id}`, `inventory/{store_id}/snapshots`, `products/{product_id}/image`, and `POST /api/v1/stores`.
- `backend_django/core/views_retailer_extra.py`: Batches (`GET`/`POST`/`PATCH`), catalog link/update/bulk/export-csv/import-csv, movements, prices (`GET`/`POST`/single/history), discounts & highlights decisions, staff, restock categories/records/trends, thresholds, listing active, inventory reconfirm, pickup reminders, notifications generate, verification documents/upload/download, product image upload, retailer performance.
- `backend_django/core/views_customer_extra.py`: Account anonymization (`DELETE /api/v1/customer/account`), notification read, pickup cancel, substitution response, restock cancel, shopping list edit/delete/item-delete, store public profile.
- `backend_django/core/views_admin_extra.py`: Pending retailers, catalog validate, category merge, duplicates list/merge, retention purge, platform settings (`GET`/`PUT`), stale inventory, support requests (`GET`/`POST`/`resolve`).
- `backend_django/core/views_intel_extra.py`: Forecasts (`generate`, `models/performance`, `models/feature-importance`, `product/{product_id}`), signals (`restock-requests`), GraphX (`runs`, `vertices`, `edges`, `communities`, `neighbors`, `subgraph`), observability (`outbox/flush`, `medallion/run`, `scheduler/run`), and `/openapi.json`.
- `backend_django/stockali_django/urls.py`: Wired all 135 Django API routes + `/django-admin/`.

## Reconciled Counts
- Total FastAPI `app.routes` objects: `138`
- Framework documentation routes (`/docs`, `/docs/oauth2-redirect`, `/redoc`, `/openapi.json`): `4`
- Business / Auth / Health operations: `134`
- Migrated to Django: `134 / 134` (**100%**)
- Pending API migration: `0`
