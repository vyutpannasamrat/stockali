# Phase 3 Data Integrity Report

## Pre- vs Post-Transition Checksum Verification
Every table in `stockali` (`40 / 40`) was checksummed before and after the Phase 3 transition using:
`SELECT count(*), md5(coalesce(string_agg(pk::text, ',' ORDER BY pk::text), '')) FROM table`

- **Comparison (`fc pre_phase3_checksums.json post_phase3_checksums.json`):** `FC: no differences encountered` (100% row count and primary-key checksum parity).
- **Alembic Version:** `0011` preserved untouched in `alembic_version`.

## Key Table Record Counts Preserved
- `stores`: >= 500 (`566`)
- `products`: >= 1,000 (`1,122`)
- `store_products`: >= 20,000 (`25,320`)
- `users`: >= 3 (including `customer1`, `retailer1`, `admin1`)

## Integrity & Concurrency Validation (`test_phase3_database_integrity.py`)
- **Unique & FK Constraints:** Duplicate `User.username` and invalid `StoreProduct.store_id` both raise `IntegrityError`.
- **PostGIS Spatial Query:** `Store.objects.filter(location__distance_lte=(Point(77.5946, 12.9716, srid=4326), D(km=15)))` returns results in `< 500ms` with `srid == 4326`.
- **Decimal & Timezone:** `Product.unit_price` returns `decimal.Decimal`; `created_at` is timezone-aware (`tzinfo is not None`).
- **Transaction Atomicity:** Forced exception inside `transaction.atomic()` rolls back `ShoppingList` + `ShoppingListItem` cleanly.
- **Concurrent Reads:** 4-thread `ThreadPoolExecutor` read test returns consistent active store counts.
