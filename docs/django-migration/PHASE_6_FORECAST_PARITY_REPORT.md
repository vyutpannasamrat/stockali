# Phase 6 Forecast Parity Report

## Persisted Forecast & Experiment Parity
- **Total Persisted Forecasts:** `>= 5,000` across `F0`, `F0+`, `F1`, `F2` (`1,848` records), and `F3` (`1,848` records).
- **Parity Fix Applied:** `forecasts_compare_view` (`core/views.py`) and `forecasts_performance_view` (`core/views_intel_extra.py`) previously capped results at `[:50]`, whereas FastAPI returned all `72` `ModelExperiment` rows. Updated both views to `[:200]`, restoring `72 / 72` exact parity.
- **Synthetic Data Labeling:** Every response preserves `is_synthetic: true` and `data_note: "[SYNTHETIC]"`.
- **Verified Endpoints:**
  - `GET /api/v1/forecasts/compare` (`200`, `72` experiments)
  - `GET /api/v1/forecasts/models/performance` (`200`, `72` experiments)
  - `GET /api/v1/forecasts/models/feature-importance` (`200`)
  - `GET /api/v1/forecasts/store/<store_id>` (`200` for owner, `403` for non-owner)
  - `GET /api/v1/forecasts/product/<product_id>` (`200`)
  - `GET /api/v1/ds/abc-xyz`, `anomalies`, `discount-outcomes`, `eda-summary`, `inventory-health` (`200`)
