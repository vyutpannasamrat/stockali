# PHASE 0 — Implementation Backlog

## Immediate Stabilization (P0/P1 Regressions)
- **WS-001 (`SHR-C-08`)**: Fix `retailer.py` (`update_pickup_status`) outbox `event_type` to conform to `pickup-request-v1` (`pickup.requested` / `pickup.unavailable`) and purge stuck invalid outbox rows.
- **WS-002 (`QA`)**: Clean up temporary `Isolated Store` rows in `test_security_acceptance.py` (`finally` block) so `test_graphx_phase3.py` reconciles (`6 + 22 = 28`).

## Remaining Core & Operational Backlog (P1/P2)
- **WS-003 (`B2C-B-05`)**: Add dedicated pytest for `products.alternate_names` search (`UNVERIFIED -> IMPLEMENTED & VERIFIED`).
- **WS-004 (`QA-E2E`)**: Add Playwright E2E suite covering Customer, Retailer, and Admin UI journeys.
- **WS-005 (`B2C-E-04`, `B2C-J-01`)**: Add `unit_price_normalized` to `/products/compare` and region/radius filter to `/customer/trends`.
- **WS-006 (`B2B-D-11/12`, `B2B-E-05/06`, `B2B-I-07/08`, `B2B-O-09`)**: Add `safety_stock`, `max_stock_level`, `moq`, `PATCH /batches/{id}`, `batch_id` on `StockMovement`, and `avg_prep_minutes`.
- **WS-007 (`BD-C-08`, `SHR-C-11`)**: Lightweight cron/scheduler for `batch_analytics.py`, forecast refresh, and 365-day event retention purge.

## Explicitly Deferred / Excluded (P3)
- `STK-03` Flutter mobile app, `B2C-A-02` / `SHR-D-07` external SMS/FCM gateways, `B2C-F-11` customer reviews, `STK-07` Redis (excluded under `3.718 GiB` RAM budget).
