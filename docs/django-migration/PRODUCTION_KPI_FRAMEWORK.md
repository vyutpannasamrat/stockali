# STOCKALI — Production KPI Framework

## Live Instrumented KPIs (`GET /api/v1/analytics/admin/overview`)
Implemented in `backend_django/core/views_ds.py` (`analytics_admin_overview_view`) computing directly from PostgreSQL:
- `active_retailers`, `registered_customers`, `active_stores`, `total_stores`, `total_products`, `pending_verifications`
- `gmv_inr` (sum of `collected` `PickupRequest.estimated_total`)
- `orders`, `average_order_value_inr`, `order_fulfillment_rate`, `repeat_purchase_rate`

## Explicitly Disclosed Unavailable Metrics (`unavailable_metrics`)
Returned honestly as `"not_instrumented_yet"` until respective modules launch:
- `active_suppliers` & `supplier_retention` (awaits `SUP-01` external supplier portal)
- `monthly_active_users` (awaits session/MAU rollup)
- `retailer_retention`, `subscription_revenue_inr`, `customer_acquisition_cost_inr`, `contribution_margin_inr` (awaits live billing & cohort tracking)

## Intelligence Validation KPIs (Pilot)
- Forecast accuracy: `F2` vs `F0+` WAPE & MASE on real observed store sales (fixed-origin rolling CV).
- Stockout reduction: % change in `StoreProduct` OOS days post-replenishment adoption.
