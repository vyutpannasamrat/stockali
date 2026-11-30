# PHASE 0 — Database Audit

## 1. Schema & Migration State
- **Current Alembic Head**: `0006` (`0001`..`0006` applied cleanly).
- **Entity Mapping**: All 27 conceptual entities from Section 7 of the original specification are mapped across `35` `public` tables (`ProductVariant` attributes are consolidated on `Product`; `Supplier` attributes are consolidated on `CustomRestockCategory`).

## 2. Constraints & Indexes Verified
- `store_products`: `uq_store_product`, `chk_current_stock_nonneg`, `chk_reorder_point_nonneg`, `chk_lead_time_pos`, `chk_pending_orders_nonneg`, `chk_reserved_stock_nonneg`, `chk_reserved_lte_current`.
- `stores`: PostGIS `Geography(POINT, 4326)` + `owner_id` FK (`users.id`).
- `store_staff`: `store_id` FK + `user_id` FK (`users.id`).
- `pickup_requests`: `stock_reserved` & `stock_released` idempotency booleans.
- `price_history`: append-only table indexed on `(store_id, product_id)`.

## 3. Data Anomalies Observed
- `stores` currently contains `8` rows (`6` seeded stores owned by `retailer1` + `2` leftover `Isolated Store` test rows from `test_security_acceptance.py`), causing `test_graphx_phase3.py` (`len(sp_v) == n_stores + n_products`) to fail (`28 != 30`).
