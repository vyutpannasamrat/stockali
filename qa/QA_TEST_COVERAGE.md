# STOCKALI — QA Test Coverage Matrix

| Area | Test Suite / File | Scope Covered | Result |
|---|---|---|---|
| **Auth & Security** | `backend/tests/test_qa_security_and_api.py`, `test_security_acceptance.py`, `e2e_full_journey.spec.ts` | Invalid/expired JWT (`401`), role escalation (`403`), customer->retailer/admin isolation (`403`), retailer->retailer cross-tenant isolation (`403`), `hashed_password` exclusion, invalid login UI error | **PASS** |
| **13-Step Business E2E** | `qa/tests/e2e_full_journey.spec.ts` (Test 3) & `backend/tests/test_e2e_remediation.py` | Retailer creates & publishes SKU (`stock=20`, `price=175`) -> Customer searches, views `Pune` availability, creates list, submits pickup -> Retailer fulfills (`accepted`->`ready`->`collected`) -> Customer sees `collected` -> API verifies `current_stock == 17` | **PASS** |
| **Customer Portal** | `qa/tests/e2e_full_journey.spec.ts` (Test 2), `test_v3_complete_platform.py` | Marketplace search, Leaflet OpenStreetMap render (0 StrictMode errors), Saved Locations add/remove, preferences | **PASS** |
| **Retailer & Admin Portals** | `qa/tests/e2e_full_journey.spec.ts` (Test 3), `test_v3_complete_platform.py` | Store scoping (`/api/v1/retailer/stores`), Simple Mode persistence across reload, replenishment, intelligence routes (`/forecasts`, `/signals`, `/research`, `/dashboard/command-center`, `/dashboard/graph-explorer`), Admin portal (`/admin`) | **PASS** |
| **Accessibility & Responsive** | `qa/tests/a11y.spec.ts` | 10 routes × 3 viewports (`1280x800`, `768x1024`, `375x812`) with `axe-core` WCAG 2.1 A/AA & overflow checks | **PASS** (`30/30`, `0` critical, `0` overflow) |
| **ML & Core Backend** | `test_evaluation.py`, `test_forecasters.py`, `test_phase_a/b/c_remediation.py`, `test_api.py`, `test_health.py` | Rolling-origin no leakage, WAPE, MASE, block bootstrap CI, tier isolation, `FOR UPDATE` concurrency | **PASS** (`37/37` total backend QA) |
| **Performance** | `qa/perf/k6_load.js`, `qa/perf/run_lighthouse.mjs` | 5-VU k6 API load + Lighthouse on 4 routes | **PASS** |
| **Excluded / Blocked in Core QA** | `test_m5.py`, `test_spark_phase2.py`, `test_streaming_lakehouse.py`, `test_graphx_phase3.py` | External Kaggle M5 CSVs absent; Spark/Kafka/MinIO optional Big Data containers not included in minimal 3-service `docker-compose.qa.yml` | **SKIPPED / NOT IN QA COMPOSE** |
