# STOCKALI — QA Performance Report

> **Environment Note:** Measured against the isolated local QA environment (`qa_frontend` running `next dev`, `qa_backend` running single-worker `uvicorn`, `qa_db` PostgreSQL 16 + PostGIS 3.5). These are conservative local QA measurements, **not** production cluster benchmarks.

---

## 1. k6 Backend API Load Test (`qa/perf/k6_load.js`)
- **Configuration:** `5` Virtual Users (`VUs`), `20s` duration, hitting `/api/v1/health`, `/api/v1/stores`, `/api/v1/products`, `/api/v1/retailer/pickups`, `/api/v1/forecasts/compare`.
- **Throughput:** `1,476` total HTTP requests (**`61.14 req/s`**), `295` completed iterations.
- **Error Rate:** **`0.00%`** (`0` failed requests; `1,475 / 1,475` checks passed).
- **Latency Distribution:**
  - `p50` (median): **`6.34 ms`**
  - `avg`: **`10.89 ms`**
  - `p90`: **`14.68 ms`**
  - `p95`: **`18.74 ms`** (Threshold `< 1000 ms`: **PASS**)
  - `max`: `3.81 s` (cold startup outlier)

---

## 2. Lighthouse Frontend Audit (`qa/perf/run_lighthouse.mjs`, `localhost:3001` dev mode)
| Route | Performance | Accessibility | Best Practices | LCP (ms) | CLS | TBT (ms) |
|---|---:|---:|---:|---:|---:|---:|
| `/login` | 86 | 100 | 96 | 975 | 0.000 | 561 |
| `/marketplace` | 79 | 98 | 100 | 2,367 | 0.005 | 786 |
| `/map` | 49 | 100 | 93 | 8,828 | 0.239 | 540 |
| `/forecasts` | 71 | 96 | 96 | 1,583 | 0.276 | 586 |

### Observations
- Dev-mode (`pnpm dev`) unminified bundles and external OpenStreetMap tile fetches inflate `/map` LCP (`8,828 ms`) and TBT (`540–786 ms`); production `next build` + `next start` cuts bundle sizes significantly (`152 kB` First Load JS on `/forecasts` & `/dashboard/graph-explorer`).
- `/forecasts` CLS (`0.276`) is driven by client-side data/chart hydration after mount.
