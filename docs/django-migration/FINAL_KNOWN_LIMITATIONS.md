# Final Known Limitations & Honest Disclosures

1. **Synthetic Research Data:** Demand forecasting (`F0`–`F3`), inventory, sales, and customer event metrics are generated synthetically (`is_synthetic = True`, labeled `[SYNTHETIC]` in UI/API) and do not prove real-world business performance.
2. **Mobile Horizontal Overflow on `/forecasts` (`375x812`):** `a11y.spec.ts` passed on desktop (`1280x800`) and tablet (`768x1024`), and failed on `375x812` mobile due to horizontal overflow on `/forecasts` (experiment comparison table).
3. **50 Mutation/Upload Endpoints Without Dedicated `pytest` Cases:** All `134/134` business/auth/health endpoints are implemented in Django and pass `manage.py check`; `85` endpoints are directly exercised in `pytest`, while `50` mutation/upload/admin endpoints rely on `manage.py check` and code parity pending dedicated `pytest` cases.
4. **Spark Execution Mode:** `stockali_spark` executes `StockaliGraphXMain` in single-container `local[2]` mode (`640m` driver memory), not a multi-node distributed cluster.
5. **Simulated Contact OTP:** `POST /api/v1/customer/verify-contact` uses demo OTP `123456` (no live SMS/SMTP gateway configured).
6. **Dependency Advisories:** `4` runtime advisories in `next > postcss` (`2 moderate`, `2 high`, `0 critical`) and upstream maintenance notes on `python-jose`/`passlib`.
7. **Historical `backend/` & `database/migrations/` Files Retained:** Kept on disk for ML training modules, Spark references, and Alembic `0011` audit history; not active in runtime.
