# STOCKALI — Baseline Test Results (Pre-Cutover)

- **FastAPI Backend (`docker compose exec backend pytest tests/ -v --show-capture=no`):** **`51 passed, 3 skipped, 0 failed`** (`209.03s`; 3 skipped = external `/data/raw/m5` archive).
- **Frontend TypeScript (`docker exec stockali_frontend npx tsc --noEmit`):** **`0` errors**.
- **Frontend Vitest (`docker exec stockali_frontend npx vitest run`):** **`4` files, `16` tests passed**.
- **Frontend Production Build (`pnpm run build`):** **`22/22` routes compiled cleanly**.
- **Django Foundation (`docker compose exec django_backend pytest -v`):** **`2 passed, 0 failed`** (`test_django_health_postgis_and_redis`, `test_django_jwt_auth_and_rbac_parity`).
- **Historical QA Baseline (`qa/QA_EXECUTION_SUMMARY.json`):** Playwright `6/6` passed; axe-core `0` critical violations (`QA-BUG-06` and `QA-BUG-07` subsequently fixed in frontend); k6 `1,476` reqs, `0.00%` error, `p95 = 18.74 ms`.
