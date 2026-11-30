# Stockout Risk Prediction
Stockout risk combines `sellable_stock = current_stock - reserved_stock`, 7-day forecasted demand (`forecasts`), `reorder_point`, `safety_stock`, and `lead_time_days` into `days_of_supply` and `stockout_risk` (`[0, 1]`), exposed via `GET /api/v1/retailer/recommendations` and `/replenishment`.
