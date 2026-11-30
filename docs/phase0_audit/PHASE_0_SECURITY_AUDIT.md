# PHASE 0 — Security Audit

## 1. Verified Security Controls
- **Authentication & RBAC**: JWT (`python-jose`) + `bcrypt`; `401` on missing/invalid tokens, `403` on cross-role access (`customer`, `retailer`, `staff`, `admin`).
- **Multi-Tenancy & Staff Permissions**: `Store.owner_id` + `StoreStaff.user_id` + `require_store_access(db, user, store_id, permission)` enforced across `retailer.py`.
- **Customer Isolation**: `customer1` vs `customer2` shopping lists (`404`), pickups (`0` leaked), and notifications (`user_id` scoped) verified.
- **Concurrency & Inventory Safety**: `SELECT ... FOR UPDATE` on `ShoppingList` (`409` on 5-way concurrent submit), `StoreProduct` (`409` on 2-way concurrent reservation), and `PickupRequest` (atomic `stock_reserved` / `stock_released` flags preventing double-reserve and double-release).
- **Suspended Store Enforcement**: Suspended stores excluded from `/stores`, `/stores/geojson`, `/products/compare`, and `POST /customer/shopping-lists` (`403`).
- **Input, Privacy & Audit**: CSV import validation (`400`/`413`), sliding-window rate limiter (`100` req/60s on `/auth/` & `/signals/events`), zero `hashed_password`/secret leaks, SHA-256 `sess_<12hex>` in GraphX, immutable `audit_logs`.

## 2. Remaining Security Hardening Items
- Add dedicated negative test for `sliding_window_rate_limit` (`429`) and `DELETE /customer/account` PII anonymization.
- Ensure temporary test stores/users created in security tests are cleaned up in `finally` blocks.
