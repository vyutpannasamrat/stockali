# PHASE 0 — Database Migration Plan

## 1. Existing Migration State (`0001` – `0006`)
- `0006_security_and_reservations.py` is already applied at head (`store_staff.user_id`, `store_products.reserved_stock` with non-negative & `<= current_stock` check constraints, `pickup_requests.stock_reserved`/`stock_released`, and append-only `price_history`).
- All 6 seeded operational stores in `stores` have `owner_id = 59be1358-2193-44b4-9640-7c28f4646f2a` (`retailer1`) verified directly in PostgreSQL.

## 2. Proposed Next Minimal Migration (`0007`, P2 — Do Not Apply During Phase 0)
| Table | Column / Change | Constraint / Index | Purpose & Rollback |
|---|---|---|---|
| `store_products` | `safety_stock INTEGER NOT NULL DEFAULT 5` | `CHECK (safety_stock >= 0)` | Separates safety stock from `reorder_point` (`B2B-D-12`). Reversible via `drop_column`. |
| `store_products` | `max_stock_level INTEGER NULL` | `CHECK (max_stock_level IS NULL OR max_stock_level >= 0)` | Supports max stock cap (`B2B-D-11`). Reversible via `drop_column`. |
| `stock_movements` | `batch_id UUID NULL` | `FK -> inventory_batches.id ON DELETE SET NULL`, index | Links movements to batches (`B2B-E-06`). Reversible via `drop_column`. |
| `custom_restock_categories` | `moq INTEGER NOT NULL DEFAULT 1` | `CHECK (moq >= 1)` | Minimum order quantity (`B2B-I-07`). Reversible via `drop_column`. |
