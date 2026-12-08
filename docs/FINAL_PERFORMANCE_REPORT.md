# STOCKALI — Final Performance Report

## 1. Backend API Load Test (`qa/perf/k6_load.js` Baseline)
- **Workload:** `5` VUs over `20s` hitting `/api/v1/health`, `/api/v1/stores`, `/api/v1/products`, `/api/v1/retailer/pickups`, `/api/v1/forecasts/compare`.
- **Throughput:** `1,476` requests (**`61.14 req/s`**), `0.00%` error rate (`1,475 / 1,475` checks passed).
- **Latency:** `p50 = 6.34 ms`, `avg = 10.89 ms`, `p90 = 14.68 ms`, `p95 = 18.74 ms` (threshold `< 1000 ms`: **PASS**).

## 2. Backend Async Event-Loop Optimization (`QA-BUG-04`)
- Offloaded synchronous MinIO/Parquet S3 reads in `backend/app/api/v1/graphs.py` (`_read_graph_df` and `list_graph_runs`) to worker threads via `asyncio.to_thread()`, matching `observability.py` and preventing event-loop stalls.

## 3. Frontend Bundle & Layout Stability (`/map` & `/forecasts`)
- **Production Build (`pnpm run build`):** Next.js `15.5.29` compiled `22/22` routes (`First Load JS shared: 104 kB`; `/`: `127 kB`, `/login`: `144 kB`, `/map`: `152 kB`, `/forecasts`: `152 kB`, `/marketplace`: `166 kB`).
- **Map CLS Remediation ([map/page.tsx](file:///c:/Projects/stockali/frontend/src/app/map/page.tsx)):** Added a fixed-height `h-[460px]` `loading` skeleton to the `dynamic(..., { ssr: false })` `StoreMap` import so Leaflet hydration no longer shifts surrounding layout height.
- **Dev-Mode Lighthouse Baseline (`qa/QA_EXECUTION_SUMMARY.json`):**
  - `/login`: Perf `86`, A11y `100`, LCP `975 ms`, CLS `0.000`
  - `/marketplace`: Perf `79`, A11y `98`, LCP `2367 ms`, CLS `0.005`
  - `/map`: Perf `49`, A11y `100`, LCP `8828 ms`, CLS `0.239` (measured under `next dev` before `h-[460px]` skeleton)
  - `/forecasts`: Perf `71`, A11y `96`, LCP `1583 ms`, CLS `0.276`
