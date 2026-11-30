# STOCKALI — Final Independent Acceptance Audit

## 1. Actual Git HEAD & Working-Tree Status
- **Starting Audited HEAD**: `d892b29` (`feat: security acceptance hardening, tests, and scored traceability`), preceded by `86bdb17`, `0dc109d`, `9fa0a0c`, `2d1b3d3`, `eed832d`, `e5c2a08`, `528e238`, `8ff9297`, `29f3725`.
- **Working Tree at Audit Start**: Clean (0 uncommitted changes).

## 2. Actual Repository & Runtime State
- **Containers (7/7 running)**: `stockali_db` (`77.13 MiB`), `stockali_backend` (`482.1 MiB`), `stockali_frontend` (`569.5 MiB`), `stockali_minio` (`155.8 MiB`), `stockali_kafka` (`343.7 MiB`), `stockali_apicurio` (`211.6 MiB`), `stockali_spark` (`178.3 MiB`). Total footprint ~`2.02 GiB` / `3.718 GiB` Docker limit.
- **Database**: Alembic at `0005 (head)` with 34 `public` application tables.

## 3. Verified Implementation Claims
- B2C Customer Portal (`/login`, `/marketplace`, `/map`, `/stores/[id]`, `/shopping-lists`, `/account`) backed by PostgreSQL + PostGIS + `pay_at_store` pickup lifecycle.
- B2B Retailer Portal (`/dashboard`, `/products`, `/inventory`, `/signals`, `/replenishment`, `/retailer/operations`) with FEFO batches, stock movements, pricing/margin alerts, restock categories, smart discounts, highlights, and pickup management.
- Admin Governance (`/admin`) with store verification review, suspend/reinstate, support requests, settings, and `audit_logs`.
- ML Pipeline (`F0`–`F3`, rolling-origin CV, `WAPE`/`MASE`, Kaggle M5 `is_synthetic=False` separation).
- Big Data & GraphX: Kafka KRaft `3.8.1`, Apicurio `2.6.2.Final` (6 schemas), MinIO Bronze/Silver/Gold, Spark `4.3.0` batch & Structured Streaming, Scala `2.13.18` GraphX (`product-association`, `store-product`, `customer-interest`) + Cytoscape.js `/dashboard/graph-explorer`.

## 4. Claims That Could Not Be Independently Verified / Corrected Claims
- **Cross-Retailer Tenant Isolation**: `User` and `Store` do not have a store-ownership foreign key (`owner_user_id`); role RBAC (`customer` vs `retailer` vs `admin`) is enforced, but two distinct `retailer` accounts are not isolated per store.
- **ML Signal Gain Claim**: On the stored `model_experiments` table (18 rows), `F0+` (`xgboost` `38.85%`, `lgbm` `39.13%`) improves over `F0` (`41.28%`/`41.27%`), whereas `F2` (`39.00%`/`39.19%`) and `F3` (`39.04%`/`39.22%`) do **not** beat `F0+` on the current seeded synthetic dataset.
- **Frontend Unit Test Coverage**: Only 2 Vitest smoke tests exist; frontend interactions were verified via `tsc --noEmit`, live browser checks, and backend integration tests rather than full frontend component test coverage.

## 5. Original Requirement Counts & Status Reconciliation
From [requirements_traceability.csv](file:///C:/STOCKALI/docs/requirements_traceability.csv):
- **Original Spec (Mandatory) Total**: **24**
  - `IMPLEMENTED & VERIFIED`: **18**
  - `PARTIALLY IMPLEMENTED`: **2** (`2.A` cross-retailer store ownership; `1.L.1-6` in-app notifications without external push/SMS)
  - `DEMO / SIMULATED`: **1** (`1.A.2` demonstration OTP `123456`)
  - `NOT IMPLEMENTED`: **3** (`1.F.11` optional customer reviews, `1.L.7-8` external push/SMS, `6.3` Flutter mobile app)
  - `BLOCKED`: **0**
  - **Reconciliation**: `18 + 2 + 1 + 3 + 0 = 24` (0 unmapped requirements).
- **Later V3 / Architectural Commitments Total**: **3** (`V3-P1`, `V3-P2`, `V3-P3` — all **3** `IMPLEMENTED & VERIFIED`).

## 6. Critical End-to-End Workflow Results
- **Customer Workflow**: Verified end-to-end (`test_v3_complete_platform.py`, `test_security_acceptance.py`, live browser).
- **Retailer Workflow**: Verified end-to-end (`test_v3_complete_platform.py`, `test_security_acceptance.py`, live browser).
- **Administrator Workflow**: Verified end-to-end (`test_v3_complete_platform.py`, `test_security_acceptance.py`).
- **Intelligence & Research Workflow**: Verified via `/api/v1/forecasts/models/performance`, `/api/v1/ds/*`, `/dashboard/command-center`, `/forecasts`, `/research`.
- **Big Data & GraphX Workflow**: Verified via `/api/v1/observability/*`, `/api/v1/graphs/*`, `/dashboard/graph-explorer`.

## 7. Security & Data-Integrity Results
- **401/403 RBAC**: Verified across customer, retailer, and admin routes.
- **Cross-Customer Isolation**: Verified (`customer2` receives `404` on `customer1`'s shopping list and `0` leaked pickups).
- **Concurrency & Race Conditions**: Verified via `asyncio.gather` (5-way concurrent shopping-list submit -> `1 x 201`, `4 x 409`; 2-way concurrent full-stock reservation -> `1 x 201`, `1 x 409`).
- **Input/CSV/State Validation**: Verified (`400` on invalid pickup state transition, `400` on negative/empty/headerless CSV, `400` on negative `received` stock movement, `409` on over-reservation).
- **Privacy & Audit**: Verified no `hashed_password`/secrets in responses, pseudonymized `sess_<12hex>` in GraphX, and `AuditLog` persistence on admin actions.

## 8. Frontend / API Integration Results
- `npx tsc --noEmit`: **0 errors**.
- `npx vitest run`: **2 passed** (`src/test/smoke.test.ts`).
- Live Chromium checks: `/dashboard`, `/dashboard/command-center`, `/dashboard/graph-explorer`, `/retailer/operations`, `/shopping-lists`, `/account` all returned HTTP 200 with 0 console/page errors.

## 9. ML, Spark, Kafka, MinIO & GraphX Results
- **Kafka & Apicurio**: 6 schemas registered, outbox -> Kafka -> MinIO Bronze/Silver/Gold pipeline verified (`test_streaming_lakehouse.py`).
- **Spark `4.3.0`**: Single-node `local[2]` execution; `batch_analytics.py` reconciled `23,780` daily sales rows against PostgreSQL.
- **GraphX (Scala `2.13.18`)**: `product-association` (`22`V/`20`E, session co-occurrence), `store-product` (`28`V/`132`E), `customer-interest` (`80,374`V/`80,448`E, SHA-256 pseudonymized).
- **ML**: 18 persisted experiments (`5` real M5 `F0`, `13` synthetic `F0`–`F3`).

## 10. Defects Found & 11. Fixes Applied
1. **P0 — Concurrent Duplicate Submission & Stock Reservation Race Condition**:
   - *Found*: `submit_shopping_list` (`customer.py`) and `record_stock_movement` (`retailer.py`) lacked row-level locking (`SELECT ... FOR UPDATE`), and `record_stock_movement` silently clamped negative stock (`max(0, ...)`) instead of rejecting over-reservations.
   - *Fixed*: Added `.with_for_update()` to both queries, rejected `quantity_delta <= 0` for `received`/`return` (`400`), and rejected insufficient stock with `409 Conflict`. Verified with concurrent `asyncio.gather` tests.
2. **P1 — `inventory-event-v1` Outbox Schema Mismatch in `retailer.py`**:
   - *Found*: `record_stock_movement` enqueued `{"current_stock", "reorder_point", "stock_out"}` which failed Apicurio `inventory-event-v1` schema validation (`previous_stock`, `new_stock`, `quantity_delta`, `reorder_point`, `is_synthetic` required).
   - *Fixed*: Updated payload to match `inventory-event-v1` and verified `test_streaming_lakehouse.py` passes (`3/3`).
3. **P2 — Cross-Retailer Store Ownership (Documented, Not Altered)**:
   - *Found*: `User`/`Store` lacks `owner_user_id`. Documented honestly as `PARTIALLY IMPLEMENTED` under `2.A` rather than introducing a risky last-minute schema rewrite.

## 12. Remaining Limitations
- Simulated OTP (`123456`) for `1.A.2`; no external SMS/push gateway (`1.L.7-8`); no Flutter mobile app (`6.3`); no customer review system (`1.F.11`); no multi-tenant `owner_user_id` isolation between two retailer accounts (`2.A`); single-node Spark `local[2]`; `F2`/`F3` do not outperform `F0+` on the current synthetic seed.

## 13. Exact Reproduction Commands
See [FINAL_TEST_EVIDENCE.md](file:///C:/STOCKALI/docs/FINAL_TEST_EVIDENCE.md) and [STOCKALI_FINAL_DEMO_GUIDE.md](file:///C:/STOCKALI/docs/STOCKALI_FINAL_DEMO_GUIDE.md).

## 14. Final Release Recommendation
**ACCEPTABLE WITH DOCUMENTED LIMITATIONS** — All P0/P1 functional, concurrency, schema, and security defects discovered during the audit have been remediated and verified (`30/30` backend tests passing, `0` TypeScript errors, `2/2` Vitest smoke tests passing, live containers healthy within `2.02 GiB / 3.718 GiB`), with all simulated/non-implemented items truthfully documented.
