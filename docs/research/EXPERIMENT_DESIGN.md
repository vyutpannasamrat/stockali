# Experiment Design
- **Central Research Question**: *Can customer availability signals—especially `oos_search` and `restock_requests`—improve demand forecasting beyond sales and inventory (`F0+`)?*
- **Validation Scheme**: Rolling-origin temporal cross-validation (`n_folds=4`, `horizon_days=7`, `random_seed=42`) with identical cutoff dates across `F0`, `F0+`, `F1`, `F2`, and `F3`.
- **Models**: `Seasonal Naive`, `Croston`, `SBA` (univariate intermittent baselines) + `XGBoost` and `LightGBM` (gradient-boosted trees).
