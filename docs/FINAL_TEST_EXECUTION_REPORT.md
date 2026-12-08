# STOCKALI — Final Test Execution Report

## 1. Backend Test Suite (`pytest`)
- **Command:** `cmd /c "docker compose exec backend pytest tests/ -v --show-capture=no"`
- **Result:** **`51 passed, 3 skipped, 0 failed`** (`209.03s`)
- **New Remediation Suite (`tests/test_final_remediation.py`):**
  - `test_b2b_onboarding_doc_upload_xlsx_import_and_pickup_expiry` — **PASSED** (verifies `B2B-A-01`, `B2B-A-04` upload/download/403/extension block, `B2B-C-04` store scoping, `B2B-C-14` `.xlsx` preview + invalid-row rollback + valid commit, `B2B-N-13` auto-expiry + stock release + idempotency, scheduled notifications, and `SHR-E-05` listing report).
- **Previously Failing Suites Now Passing:**
  - `tests/test_e2e_remediation.py` — **PASSED**
  - `tests/test_graphx_phase3.py` (2 tests) — **PASSED**
  - `tests/test_security_acceptance.py` (5 tests) — **PASSED**
  - `tests/test_spark_phase2.py::test_observability_includes_spark_and_reconciliation` — **PASSED**
- **Skipped (3 — External Kaggle M5 Dataset):**
  - `tests/test_m5.py::test_m5_archive_schema_and_relationships` (SKIPPED — `/data/raw/m5` not mounted)
  - `tests/test_m5.py::test_m5_panel_mapping_is_non_synthetic_and_f0_only` (SKIPPED — `/data/raw/m5` not mounted)
  - `tests/test_spark_phase2.py::test_spark_m5_non_synthetic_isolation` (SKIPPED — `/data/raw/m5` not mounted)

## 2. Frontend Checks (`stockali_frontend`)
- **TypeScript (`npx tsc --noEmit`):** Exited `0` (**0 errors**).
- **Vitest (`npx vitest run`):** **`4` test files passed, `16` tests passed** (`smoke.test.ts` 2, `phase_d.test.ts` 2, `i18n_parity.test.tsx` 4, `ux_accessibility.test.tsx` 8).
- **Production Build (`pnpm run build`):** Next.js `15.5.29` compiled `22/22` routes cleanly.
- **ESLint (`pnpm run lint`):** **NOT CONFIGURED** (`next lint` prompts interactively because `eslint` / `.eslintrc.json` is not in `frontend/package.json`).
- **Live HTTP Route Check:** `/` (`200`), `/login` (`200`), `/marketplace` (`200`), `/map` (`200`), `/inventory` (`200`), `/retailer/operations` (`200`), `/forecasts` (`200`), `/admin/workspace` (`200`), `/dashboard/sales-analytics` (`200`).

## 3. Big Data & Spark Verification (`stockali_spark`)
- `batch_analytics.py`: `status: success` (`392,279` daily sales rows, `61,680` weekly sales rows, `426,960` daily inventory rows).
- `run_graphx.sh`: `product-association` (`1,122` vertices, `6,734` edges), `store-product` (`1,688` vertices, `25,320` edges), `customer-interest` (`277,440` vertices, `499,456` edges).

## 4. QA Playwright / axe-core / k6 / Lighthouse Baseline (`qa/QA_EXECUTION_SUMMARY.json`)
- `qa/node_modules` is not installed on the Windows host (executed in the isolated QA container); baseline recorded `6/6` Playwright E2E specs passing, `0` critical axe-core violations (`0` horizontal overflows across 30 viewport checks), and k6 `1,476` requests with `0.00%` errors (`p95 = 18.74 ms`).
