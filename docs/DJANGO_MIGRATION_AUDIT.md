# STOCKALI — Stage 1: FastAPI-to-Django Repository & Architecture Audit

**Baseline Branch:** `main` (commit `768f71f` + uncommitted Phase 1–9 FastAPI/Frontend/Docs remediation)  
**Target:** Parallel Django 5 + Django REST Framework + GeoDjango (`PostGIS`) + Celery + Redis migration without breaking the existing FastAPI service (`backend/`) or PostgreSQL data.

---

## 1. Exact API Route Inventory (`138` total routes / `134` API endpoints)
| Prefix | Count | Source Module (`backend/app/api/v1/`) |
|---|---:|---|
| `/api/v1/retailer` | 43 | `retailer.py` |
| `/api/v1/customer` | 21 | `customer.py` |
| `/api/v1/admin` | 16 | `admin.py` |
| `/api/v1/graphs` | 8 | `graphs.py` |
| `/api/v1/products` | 8 | `products.py` |
| `/api/v1/forecasts` | 6 | `forecasts.py` |
| `/api/v1/ds` | 5 | `datascience.py` |
| `/api/v1/observability` | 5 | `observability.py` |
| `/api/v1/analytics` | 4 | `analytics.py` |
| `/api/v1/signals` | 4 | `signals.py` |
| `/api/v1/stores` | 4 | `stores.py` |
| `/api/v1/auth` | 3 | `auth.py` |
| `/api/v1/inventory` | 3 | `inventory.py` |
| `/api/v1/sales` | 2 | `sales.py` |
| `/api/v1/health` | 1 | `health.py` |
| `/` + OpenAPI docs | 5 | `main.py` (`/`, `/docs`, `/docs/oauth2-redirect`, `/openapi.json`, `/redoc`) |

## 2. Database Inventory (`40` PostgreSQL 16 + PostGIS 3.5 Tables)
`audit_logs`, `custom_restock_categories`, `customer_events`, `customer_profiles`, `data_lineage`, `data_quality_checks`, `dead_letter_events`, `discount_recommendations`, `forecasts`, `india_cities`, `india_districts`, `india_localities`, `india_states`, `inventory_batches`, `inventory_snapshots`, `model_experiments`, `notifications`, `outbox_events`, `pickup_request_items`, `pickup_requests`, `pipeline_runs`, `platform_settings`, `price_history`, `price_records`, `products`, `replenishment_recommendations`, `restock_records`, `restock_requests`, `sales`, `shopping_list_items`, `shopping_lists`, `stock_movements`, `store_highlights`, `store_products`, `store_staff`, `store_verifications`, `stores`, `support_requests`, `synthetic_dataset_runs`, `users`.

- **Current Alembic Head:** `0011` (`0011_p0_p1_and_partial_remediation.py`).
- **Django Migration Strategy:** Map all 40 tables with `managed = False` initially (or `--fake-initial` against the live DB) so existing tables, PostGIS `Geography(POINT, srid=4326)` columns, constraints, and data are preserved 100% intact.

## 3. Auth, Background Jobs & Integrations
- **Auth:** `HS256` JWT (`iss=stockali-api`, `aud=stockali-client`, 60m expiry) + `passlib` bcrypt hashes + sliding-window rate limiter on `/api/v1/auth/*` and `/api/v1/signals/events`.
- **ML & Big Data:** `app/ml/` (`SeasonalNaive`, `Croston`, `SBA`, `XGBoost`, `LightGBM`, `F0`–`F3` tiers), `app/streaming/` (Outbox + Kafka + Apicurio + `automation.py` expiry/notifications + `scheduler.py`), `app/lakehouse/` (MinIO Bronze/Silver/Gold + Spark/GraphX readers).
- **Current Stack Gap Disclosure:** **Redis, Celery, Airflow, dbt, and MLflow are NOT currently deployed** in `docker-compose.yml` (background scheduling runs in-process via `scheduler.py`).

## 4. Phased Migration Order
1. **Stage 1 (Complete):** Route, model, auth, and integration inventory.
2. **Stage 2:** Parallel `backend_django/` project (Django 5 + DRF + `django.contrib.gis` + `djangorestframework-simplejwt` compatible with existing `HS256` `sub`/`role` claims + Celery/Redis).
3. **Stage 3:** Map all 40 SQLAlchemy models to GeoDjango/Django ORM (`db_table` preserved, non-destructive).
4. **Stage 4–6:** Migrate Auth/RBAC, Customer, Retailer, Admin, Inventory, Analytics, Forecasts, DS, Graphs, and Observability endpoints with 1:1 JSON contract parity.
5. **Stage 7–8:** Verify ML, Kafka, Spark, MinIO, Celery/Redis, run full regression suite against Django, then cut over port `8000` from FastAPI to Django.
