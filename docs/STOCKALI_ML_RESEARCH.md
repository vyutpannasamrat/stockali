# STOCKALI — Machine Learning & Central Research Experiment

## Research Question
**Can customer availability signals, especially out-of-stock searches (`oos_search`) and explicit restock requests (`notify_me`), improve demand forecasting and inventory decisions beyond sales history alone?**

## Signal-Tier Isolation (`F0` – `F3`)
| Tier | Features Included | Strict Isolation Rule |
|---|---|---|
| `F0` | Lagged sales (`1,7,14,28`), rolling mean/std (`7,14,28`), nonzero days, days since last sale, price, promo, calendar | No inventory or customer signals |
| `F0+` | `F0` + lagged closing stock, stockout days (`7,28`), stock-to-sales ratio, availability flag | No customer signals |
| `F1` | `F0+` + normalized page views & general searches (`7,28`) | No OOS/restock/pickup signals |
| `F2` | `F1` + `oos_searches` (`7,28`), `notify_me` (`7,28`), `unique_sessions` (`7,28`) | **Primary comparison vs `F0+`** |
| `F3` | `F2` + `unavailable_pickup` (`7,28`) | Full signal tier |

## Models & Validation Methodology
- **Models:** Seasonal Naive, Croston, SBA, XGBoost, LightGBM (fixed random seed, reproducible pipelines in `backend/app/ml/`).
- **Validation:** Strict rolling-origin temporal cross-validation (`k >= 1` day lag windows, zero future leakage).
- **Metrics:** WAPE, MASE, relative improvement, and bootstrap confidence intervals.
- **Dataset Provenance:**
  - Synthetic operational dataset (`is_synthetic=True`): 6 stores, 22 products, 132 store-product pairs, ~23,760+ daily sales/inventory snapshots, ~80,600+ customer events. Explicitly labeled `[SYNTHETIC]` across UI and APIs.
  - External M5 benchmark (`is_synthetic=False`, `data/raw/m5/`): Strictly `F0` historical sales-only benchmark, never mixed with synthetic data.
