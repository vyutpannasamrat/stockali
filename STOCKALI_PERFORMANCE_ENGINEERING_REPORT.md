# STOCKALI — Performance & Smoothness Engineering Report

**Repository:** `C:/Projects/stockali`  
**Branch:** `remediation-master`  
**Optimization Commit:** `ea8bc38`  
**Environment:** Docker Compose (`stockali_backend` Python 3.12, `stockali_frontend` Next.js 15.5.29 / React 19.0.9, `stockali_db` PostgreSQL 16 + PostGIS 3.5)

---

## 1. Initial Baseline
Before optimization (`f4255d8`), production build (`npx next build`) and live Docker API benchmarks revealed:
- **Shared First Load JS:** `104 kB`
- **Heaviest Routes (First Load JS):**
  - `/dashboard/graph-explorer`: `289 kB` (`142 kB` route chunk — eager `cytoscape` import)
  - `/forecasts`: `269 kB` (`7.24 kB` route chunk — eager `recharts` import)
  - `/dashboard`: `262 kB`
  - `/signals`: `261 kB`
  - `/research`: `258 kB`
- **Route Loading Skeletons:** `0` `loading.tsx` boundaries across `frontend/src/app/`.
- **Slowest API Endpoints (Admin scope across 569 stores):**
  - `/api/v1/retailer/pickups`: `30,017.2 ms` cold / `28,385.3 ms` warm (`12,810,102 B`)
  - `/api/v1/retailer/batches`: `2,507.8 ms` cold / `2,675.4 ms` warm (`17,249,612 B`)
  - `/api/v1/retailer/prices`: `2,044.7 ms` cold / `1,858.2 ms` warm (`10,797,620 B`)
  - `/api/v1/ds/abc-xyz`: `2,624.4 ms` cold / `1,629.4 ms` warm (`210,945 B`)
  - `/api/v1/graphs/customer-interest/subgraph?max_edges=100`: `2,090.0 ms` cold / `862.1 ms` warm (`100,451 B`)
  - `/api/v1/observability/spark/reconciliation`: `247.3 ms` cold / `2,811.0 ms` warm (`589 B`)

---

## 2. Identified Bottlenecks
1. **N+1 SQL Query + Unpaginated Dump in `GET /api/v1/retailer/pickups`:** Iterated every `PickupRequest` and ran a separate `PickupRequestItem` query per row (`30.0 s`, `12.8 MB`).
2. **Unpaginated Retailer Lists (`GET /batches`, `GET /prices`):** Dumped all rows across all accessible stores (`17.2 MB` and `10.8 MB`).
3. **Eager 10-Request Mount in `/retailer/operations`:** `loadAll()` fired all 10 API endpoints (`Promise.all`) on initial mount regardless of active tab.
4. **Python/Pandas Aggregation in `GET /api/v1/ds/abc-xyz`:** Fetched tens of thousands of `(product, sale_date)` rows into pandas and looped with `.iterrows()` (`2.62 s`).
5. **Eager Bundle Imports:** `cytoscape` (`~137 kB`) on `/dashboard/graph-explorer` and `recharts` (`~117 kB`) on `/forecasts` blocked initial route JS hydration.
6. **Missing Intelligence Route Skeletons & Reduced-Motion Support:** No `loading.tsx` boundaries on Intelligence routes and no `prefers-reduced-motion` guard in `globals.css`.
7. **Forecasts Endpoint Cohort & Scalar Safety:** `get_feature_importance()` lacked `.limit(1)` (risking `MultipleResultsFound` 500s) and `compare_tiers()` did not order by `n_series DESC, evaluated_at DESC`.

---

## 3. Changes Implemented
- **Backend N+1 & Pagination (`retailer.py`):**
  - Replaced `GET /api/v1/retailer/pickups` per-row query loop with a single batched `WHERE pickup_request_id IN (...)` query + `limit=100, offset=0`.
  - Added `limit=200, offset=0` pagination to `GET /api/v1/retailer/batches` and `GET /api/v1/retailer/prices`.
- **SQL Pushdown (`datascience.py`):**
  - Rewrote `GET /api/v1/ds/abc-xyz` using a PostgreSQL CTE (`daily_sales` -> `SUM`, `AVG`, `STDDEV_SAMP`) so PostgreSQL returns 1 row per product instead of daily rows into pandas.
- **Forecasts Query Safety (`forecasts.py`):**
  - Added `.limit(1)` to `get_feature_importance()` and ordered `ModelExperiment` queries by `n_series.desc(), evaluated_at.desc()`.
- **Frontend Code Splitting & Tab Lazy Loading:**
  - Converted `cytoscape` in `dashboard/graph-explorer/page.tsx` to dynamic `await import("cytoscape")`.
  - Extracted `ForecastChart` (`components/charts/ForecastChart.tsx`) and loaded it via `next/dynamic(..., { ssr: false })` in `forecasts/page.tsx`.
  - Replaced `loadAll()` 10-way `Promise.all` in `retailer/operations/page.tsx` with tab-scoped lazy loading (`loadTab`) and per-tab caching.
  - Added `IntelligenceSkeleton` and `loading.tsx` for `/forecasts`, `/signals`, `/research`, `/dashboard/command-center`, and `/dashboard/graph-explorer`.
  - Added `@media (prefers-reduced-motion: reduce)` in `globals.css`.

---

## 4. Files Changed
- `backend/app/api/v1/retailer.py`
- `backend/app/api/v1/datascience.py`
- `backend/app/api/v1/forecasts.py`
- `frontend/src/app/dashboard/graph-explorer/page.tsx`
- `frontend/src/app/forecasts/page.tsx`
- `frontend/src/components/charts/ForecastChart.tsx` *(new)*
- `frontend/src/app/retailer/operations/page.tsx`
- `frontend/src/components/ui/IntelligenceSkeleton.tsx` *(new)*
- `frontend/src/app/{forecasts,signals,research,dashboard/command-center,dashboard/graph-explorer}/loading.tsx` *(new)*
- `frontend/src/app/globals.css`
- `docs/FRONTEND_PERFORMANCE_STANDARDS.md` *(new)*

---

## 5. Before-and-After Measurements

### Frontend Production Build (`npx next build`)
| Route | Before First Load JS | After First Load JS | Delta |
|---|---:|---:|---:|
| `/dashboard/graph-explorer` | `289 kB` (`142 kB` route) | `152 kB` (`4.79 kB` route) | **`-137 kB` (`-47.4%`)** |
| `/forecasts` | `269 kB` (`7.24 kB` route) | `152 kB` (`4.28 kB` route) | **`-117 kB` (`-43.5%`)** |
| Shared by all | `104 kB` | `104 kB` | `0 kB` |

### Backend API Latency & Payload (Live Docker Benchmark)
| Endpoint | Before (Cold / Warm / Size) | After (Cold / Warm / Size) | Speedup (Warm) |
|---|---|---|---|
| `/api/v1/retailer/pickups` | `30,017.2 ms` / `28,385.3 ms` / `12.8 MB` | `92.7 ms` / `36.9 ms` / `103 KB` | **`769x` faster (`-99.2%` payload)** |
| `/api/v1/retailer/batches` | `2,507.8 ms` / `2,675.4 ms` / `17.2 MB` | `240.7 ms` / `44.9 ms` / `91 KB` | **`59.6x` faster (`-99.5%` payload)** |
| `/api/v1/retailer/prices` | `2,044.7 ms` / `1,858.2 ms` / `10.8 MB` | `64.0 ms` / `35.8 ms` / `86 KB` | **`51.9x` faster (`-99.2%` payload)** |
| `/api/v1/ds/abc-xyz` | `2,624.4 ms` / `1,629.4 ms` / `211 KB` | `422.2 ms` / `259.0 ms` / `211 KB` | **`6.3x` faster** |

*Note: Core Web Vitals (`LCP`, `INP`, `CLS`) were not measured with an automated Lighthouse/CrUX harness in this Docker environment; browser responsiveness and zero layout overflow were verified via live Chromium inspection.*

---

## 6 & 7. Routes Tested — Desktop (`1280x800`) & Mobile (`375x812`)
Live Chromium verification (`http://localhost:3000`, host-observed):
- **Routes checked (all HTTP `200`, `0` console/page errors, `0` failed API requests, `0` mobile horizontal overflow):**
  1. `/marketplace` (Light Operational)
  2. `/dashboard` (Light Operational)
  3. `/retailer/operations` (Light Operational — verified initial load fetches only `pickups`; `batches`, `movements`, `discounts`, and `restock-categories` load lazily on tab click)
  4. `/forecasts` (Dark Intelligence)
  5. `/signals` (Dark Intelligence)
  6. `/research` (Dark Intelligence)
  7. `/dashboard/command-center` (Dark Intelligence)
  8. `/dashboard/graph-explorer` (Dark Intelligence — verified dynamic Cytoscape ESM chunk load and 3 `<canvas>` layers rendering `93` nodes / `80` edges)

---

## 8. Backend and Database Findings
- No schema migrations were required.
- All slow OLTP retailer endpoints now execute in `< 45 ms` warm and `< 105 KB` default payload.

---

## 9. Remaining Bottlenecks
1. **MinIO Parquet Read Endpoints (`/api/v1/graphs/{type}/summary`, `/subgraph`, `/observability/spark/reconciliation`):** Read Parquet objects from MinIO on demand (`471 ms`–`4,081 ms` cold, `201 ms`–`1,467 ms` warm). Left un-cached to preserve live MinIO/PG consistency and avoid stale reconciliation state.
2. **Remaining Eager Recharts Pages (`/dashboard`, `/signals`, `/research`):** Retained `258–262 kB` First Load JS; can apply the same `ForecastChart` `next/dynamic` pattern if further bundle reduction is desired.
3. **Full-Suite Spark Observability Test Isolation:** `test_spark_phase2.py::test_observability_includes_spark_and_reconciliation` remains sensitive to `pipeline_runs` `LIMIT 15` ordering during cumulative full-suite runs.

---

## 10. Test Results
- **Frontend TypeScript (`npx tsc --noEmit`):** `0` errors.
- **Frontend Unit Tests (`npx vitest run`):** `4` test files passed, `15/15` tests passed (`2.72 s`).
- **Frontend Production Build (`npx next build`):** `20/20` static/dynamic routes compiled cleanly (`exit 0`).
- **Backend Regression Suites (`pytest` across 11 suites: `test_health`, `test_api`, `test_evaluation`, `test_forecasters`, `test_india_ecosystem`, `test_phase_a_remediation`, `test_phase_b_remediation`, `test_phase_c_remediation`, `test_security_acceptance`, `test_v3_complete_platform`, `test_graphx_phase3`):** **`41 passed, 0 failed`** (`185.58 s`).

---

## 11. Future 21st.dev Integration Standards
Documented in [docs/FRONTEND_PERFORMANCE_STANDARDS.md](file:///c:/Projects/stockali/docs/FRONTEND_PERFORMANCE_STANDARDS.md), covering dependency auditing, `"use client"` scoping, `next/dynamic` lazy loading, Dual-Layer theme parity (`INTEL_SURFACE` / `globals.css`), 4-language `useI18n()` parity, `prefers-reduced-motion`, mobile `min-h-[44px]` touch targets, and the pre-commit checklist.

---

## 12. Exact Git Commit Hash
- Optimization & Standards Commit: `ea8bc38` on branch `remediation-master`.
