# PHASE 0 — Test Coverage Audit

## 1. Executed Test Results (Latest Verified Run)
- **Backend (`docker exec stockali_backend pytest tests/ -v`)**: **30 passed, 2 failed, 0 skipped** (`105.74s`, `32` total tests).
  - **Passing (30)**: `test_health.py` (2/2), `test_api.py` (4/4), `test_evaluation.py` (4/4), `test_forecasters.py` (3/3), `test_m5.py` (2/2), `test_security_acceptance.py` (5/5), `test_spark_phase2.py` (4/4), `test_v3_complete_platform.py` (3/3), `test_graphx_phase3.py` (`1/2`), `test_streaming_lakehouse.py` (`2/3`).
  - **Failing (2)**:
    1. `test_streaming_lakehouse.py::test_real_business_workflows_outbox_kafka_and_medallion` (`pickup.packing`/`pickup.cancelled` rejected by `pickup-request-v1` schema enum).
    2. `test_graphx_phase3.py::test_graphx_parquet_integrity_reconciliation_and_privacy` (`8` stores in DB vs `6` in GraphX Parquet due to uncleaned test stores).
- **Frontend TypeScript (`docker exec stockali_frontend npx tsc --noEmit`)**: **0 errors**.
- **Frontend Vitest (`docker exec stockali_frontend npx vitest run`)**: **1 test file passed, 2 tests passed** (`src/test/smoke.test.ts`).

## 2. Coverage Gaps
- No automated Playwright E2E browser tests.
- No dedicated automated test yet for `products.alternate_names` (`B2C-B-05`), `sliding_window_rate_limit` (`429`), or `DELETE /customer/account` (`B2C-A-10`).
