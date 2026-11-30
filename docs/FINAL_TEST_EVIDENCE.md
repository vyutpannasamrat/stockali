# STOCKALI — Final Independent Test Evidence

## 1. Backend Full Regression Suite (`pytest`)
- **Command**: `docker exec stockali_backend pytest tests/ -v`
- **Result**: **30 passed, 0 failed, 0 skipped** (`88.49s`, Python `3.12.16`, `pytest-8.3.4`).
- **Breakdown by Suite**:
  - `tests/test_health.py` (2 passed): `3.A`, health/readiness endpoints.
  - `tests/test_api.py` (4 passed): `1.C`, `1.D`, `2.B`, `3.B` (PostGIS geospatial, inventory, signals, RBAC).
  - `tests/test_evaluation.py` (4 passed): `5.B` (rolling-origin no leakage, WAPE, MASE, bootstrap CI).
  - `tests/test_forecasters.py` (3 passed): `5.B` (Seasonal Naive, Croston, SBA, XGBoost, LightGBM reproducibility, signal-tier isolation).
  - `tests/test_m5.py` (2 passed): `5.B` (Kaggle M5 non-synthetic `is_synthetic=False`, `F0`-only panel mapping).
  - `tests/test_streaming_lakehouse.py` (3 passed): `1.B`, `1.I`, `3.C`, `V3-P1` (GET safety, Apicurio 6 schemas + rejection, outbox -> Kafka -> MinIO Bronze/Silver/Gold).
  - `tests/test_spark_phase2.py` (4 passed): `5.C-orig`, `V3-P2` (Spark 4.3.0 batch reconciliation, ML tier isolation, M5 isolation, Structured Streaming dedup).
  - `tests/test_graphx_phase3.py` (2 passed): `V3-P3` (GraphX Parquet integrity, reconciliation, PII privacy, Graph API pagination & RBAC).
  - `tests/test_v3_complete_platform.py` (2 passed): `1.A`–`1.L`, `2.A`–`2.P`, `4.A`, `5.A` (end-to-end B2C, B2B, DS, Admin workflows).
  - `tests/test_security_acceptance.py` (4 passed): `1.A`, `1.G`, `1.H`, `2.A`–`2.D`, `4.A` (401/403 RBAC, cross-customer isolation, 5-way concurrent duplicate submit `409`, 2-way concurrent inventory reservation lock `409`, negative adjustment `400`, CSV validation `400`, secret privacy, Admin `AuditLog`).
- **Environmental Note**: `test_spark_phase2.py::test_observability_includes_spark_and_reconciliation` compares Spark Gold Parquet against live PostgreSQL `sales`; whenever tests insert new `Sale` rows into PostgreSQL, `batch_analytics.py` must be refreshed (`daily_sales_rows: 23780`) before re-running reconciliation.

## 2. Frontend Typecheck & Unit Tests
- **TypeScript Check**: `docker exec stockali_frontend npx tsc --noEmit` -> **0 errors** (exit code `0`).
- **Unit Tests**: `docker exec stockali_frontend npx vitest run` -> **1 test file passed, 2 tests passed** (`src/test/smoke.test.ts`, `2.16s`).
- **Coverage Limitation**: The 2 Vitest tests are smoke tests only; UI workflow verification relies on live Chromium browser checks (`/dashboard`, `/dashboard/command-center`, `/dashboard/graph-explorer`, `/retailer/operations`, `/shopping-lists`, `/account` -> HTTP 200, 0 console/page errors) plus backend API integration tests.

## 3. Database, Spark & GraphX Verification
- **Alembic**: `docker exec stockali_backend alembic current` -> `0005 (head)` (34 `public` application tables).
- **Spark Batch**: `docker exec stockali_spark python3 /opt/spark-jobs/batch_analytics.py` -> `status: success`, `daily_sales_rows: 23780`, `weekly_sales_rows: 3452`, `daily_inventory_rows: 23760`.
- **ML Experiments (`model_experiments`, 18 rows)**: Verified via PostgreSQL query against `m5_real_F0_*` (`is_synthetic=false`, `lgbm` WAPE `43.97%`, `xgboost` `44.45%`, `sba` `47.93%`, `croston` `48.99%`, `seasonal_naive` `51.56%`) and `rolling_origin_*` (`is_synthetic=true`, `F0+` `xgboost` `38.85%` / `lgbm` `39.13%` vs `F2` `39.00%`/`39.19%` and `F3` `39.04%`/`39.22%`).
- **GraphX API**: Verified via `/api/v1/graphs/{graph_type}/summary` -> `product-association` (`22` vertices, `20` edges), `store-product` (`28` vertices, `132` edges), `customer-interest` (`80374` vertices, `80448` edges).
