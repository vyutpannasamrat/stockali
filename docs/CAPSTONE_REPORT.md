# STOCKALI — Capstone Documentation, Data Dictionary & Demo Guide

## 1. Data Dictionary

| Table | Key Columns | Purpose |
|---|---|---|
| `users` | `id`, `username`, `hashed_password`, `role` (`customer`, `retailer`, `admin`) | JWT + RBAC authentication |
| `stores` | `id`, `owner_id`, `name`, `region`, `address`, `latitude`, `longitude`, `location` (`Geography(POINT, 4326)`), `is_synthetic` | Local retail stores with PostGIS spatial indexing |
| `products` | `id`, `sku`, `name`, `category`, `unit_price`, `unit_cost`, `demand_pattern`, `is_synthetic` | Product catalog (`fast`, `slow`, `intermittent`, `seasonal`, `regular`) |
| `store_products` | `store_id`, `product_id`, `current_stock`, `reorder_point`, `lead_time_days`, `pending_orders` | Live store-product inventory & replenishment parameters |
| `inventory_snapshots` | `store_id`, `product_id`, `snapshot_date`, `closing_stock`, `stock_out_flag` | Daily end-of-day inventory state for F0+ features |
| `sales` | `store_id`, `product_id`, `sale_date`, `units_sold`, `revenue`, `price`, `is_promo` | **Observed** point-of-sale transactions (censored by stock) |
| `customer_events` | `store_id`, `product_id`, `session_id`, `event_type`, `event_date`, `is_bot_suspected`, `is_deduplicated` | Customer signals (`view`, `search`, `oos_search`, `notify_me`, `unavailable_pickup`) |
| `restock_requests` | `store_id`, `product_id`, `user_id`, `session_id`, `status` | Customer restock / notify-me requests |
| `forecasts` | `store_id`, `product_id`, `model_tier`, `model_name`, `forecast_date`, `horizon_days`, `predicted_units`, `confidence_lower`, `confidence_upper` | **Estimated** 7-day demand predictions (separate from observed sales) |
| `replenishment_recommendations` | `store_id`, `product_id`, `model_tier`, `current_stock`, `pending_orders`, `lead_time_days`, `forecast_demand_lead_time`, `safety_stock`, `suggested_reorder_qty`, `risk_level`, `explanation` | Actionable reorder quantities without auto-ordering |
| `model_experiments` | `model_tier`, `model_name`, `horizon_days`, `wape`, `mase`, `relative_wape_improvement`, `ci_lower`, `ci_upper`, `feature_importance_json`, `error_distribution_json` | Rolling-origin validation metrics across F0–F3 |

---

## 2. Research Methodology & Limitations

- **Research Question:** Can customer interactions involving unavailable products improve 7-day retail demand forecasting beyond historical sales and inventory information?
- **Signal Tiers (strictly isolated):**
  - **F0:** Historical sales lags (`1, 7, 14, 28`), rolling means/stds, non-zero days, days since last sale, price, promo, calendar.
  - **F0+:** F0 + lagged closing stock, stock-out days (7d, 28d), stock-to-sales ratio, availability flag.
  - **F1:** F0+ + normalized lagged product views & searches.
  - **F2:** F1 + lagged out-of-stock searches, notify-me requests, unique customer sessions.
  - **F3:** F2 + lagged unavailable pickup events.
- **Validation Protocol:** 4-fold rolling-origin cross-validation (`horizon=7` days) with strict temporal isolation (all features lagged via `.shift(1)`).
- **Metrics:** WAPE (%), MASE (vs seasonal naïve), 95% bootstrap confidence intervals, and relative WAPE improvement vs F0+.
- **Synthetic Data & M5 Limitation:**
  - All operational customer-signal evaluations use synthetically generated data (`seed=42`, labeled `[SYNTHETIC]`) because public datasets like M5 (`app/data/m5_importer.py`) contain historical sales, prices, and calendar events only—not customer search or notify-me logs.
  - On the synthetic dataset where the target is *observed (inventory-censored) sales*, F0+ inventory state drives the primary accuracy gain over F0, while F2 unmet-demand deltas are reported transparently as measured rather than overclaimed.

---

## 3. Capstone Report Structure

1. **Abstract & Problem Statement** — Inventory censoring in traditional POS forecasting.
2. **Literature Review** — Intermittent demand (Croston, SBA), gradient boosting (XGBoost, LightGBM), censored demand & lost-sales signals.
3. **System Architecture** — Next.js 15 + FastAPI + PostgreSQL 16/PostGIS + Docker Compose.
4. **Data Engineering & Signal Pipeline** — Schema design, PostGIS spatial indexing, bot filtering & session deduplication, M5 vs synthetic operational data.
5. **Machine Learning Methodology** — F0–F3 feature hierarchy, temporal leakage prevention, rolling-origin CV, WAPE/MASE.
6. **Experimental Results & Discussion** — F2 vs F0+ comparison, feature importance, honest interpretation of censored sales targets.
7. **Geospatial & Replenishment Intelligence** — PostGIS `ST_DWithin`/`ST_Distance`, safety-stock reorder formula.
8. **Conclusion & Future Work** — Real-world pilot integration and censored-demand Tobit/quantile modeling.

---

## 4. Presentation Outline (10 Slides)

1. Title & Motivation (The "Invisible Unmet Demand" Problem)
2. Primary Research Question (F2 vs F0+)
3. System Architecture (5 Integrated Subsystems)
4. Database & Geospatial Design (PostgreSQL 16 + PostGIS)
5. Live Demo: Customer Marketplace & Signal Capture (`notify_me`, `oos_search`, `unavailable_pickup`)
6. ML Pipeline & Leakage-Free Feature Tiers (F0 → F3)
7. Rolling-Origin Evaluation Results (Seasonal Naïve, Croston, SBA, XGBoost, LightGBM)
8. Explainability & Replenishment Engine (`Q = max(0, D_LT + SS - I - P)`)
9. Limitations & Research Integrity (Synthetic Data & Censored Target)
10. Conclusion & Q&A

---

## 5. Demonstration Script (5 Minutes)

1. **Start Stack:** `docker compose up -d` → show `http://localhost:8000/api/v1/health` (PostGIS connected).
2. **Customer Flow (`/marketplace` → `/products/[id]` → `/map`):** Search a product, inspect PostGIS store distances on Leaflet map, click **Notify Me** on an out-of-stock store to generate a live `notify_me` signal.
3. **Retailer Dashboard (`/dashboard` → `/inventory`):** Sign in as `retailer1` / `stockali123`, show real DB KPIs, 30-day observed sales chart, and stockout alerts.
4. **Signals & Forecasts (`/signals` → `/forecasts` → `/replenishment`):** Show bot-filtered demand signals, 7-day LightGBM F2 forecast with residual interval, and explainable reorder quantities.
5. **Research Showcase (`/research`):** Present the F0–F3 rolling-origin WAPE/MASE comparison table, F2 vs F0+ summary, feature importance, and synthetic-data disclaimer.
