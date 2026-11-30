# STOCKALI — Phased Implementation Roadmap

**Audited Baseline:** `9889fb2` (`381` Verified, `63` Partial, `1` Demo, `13` Not Implemented, `0` Blocked, `0` Unverified = `458` Total)

---

## Phase 1 — Core Release Blockers (`P0`, Must Complete Before Production Multi-Tenant Use)
| Order | Req IDs | Work Item | Complexity | Dependencies | Acceptance Gate |
|---:|---|---|---:|---|---|
| 1 | `B2B-A-02`, `B2B-A-08` | Alembic `0006`: `stores.owner_user_id`, `store_staff.user_id`, `require_store_access()` | L | PostgreSQL, `users` | Cross-retailer isolation `403` test passes |
| 2 | `B2B-D-13` | `store_products.reserved_stock` + atomic reserve/release on pickup accept/cancel/collect | M | `0006`, `FOR UPDATE` | Concurrent pickup accept race test passes |
| 3 | `ADM-A-04`, `B2B-A-12` | Filter `suspended` stores from B2C `/products`, `/compare`, `/stores/nearby` | S | `StoreVerification` | Suspended store returns 0 B2C results |

## Phase 2 — Core Product Completeness (`P1`, High-Impact Customer & Retailer UX)
| Order | Req IDs | Work Item | Complexity | Dependencies | Acceptance Gate |
|---:|---|---|---:|---|---|
| 4 | `B2C-G-05`, `06`, `15` | Draft shopping-list `PATCH` / item `DELETE` + customer pickup `cancel` | M | `ShoppingList`, `PickupRequest` | Customer edits draft & cancels before packing |
| 5 | `B2B-N-03`, `07`, `B2C-G-16` | Join `current_stock` into `/retailer/pickups` + recalculate `estimated_total` on confirm | S | `PickupRequestItem` | Inline stock visible; total matches confirmed |
| 6 | `B2B-C-03`, `09`, `10`, `B2B-D-15` | Canonical product link, `PATCH /catalog/{id}`, `is_active` pause toggle | M | `Product`, `StoreProduct` | Store links/edits/pauses SKUs cleanly |
| 7 | `SHR-C-08`, `SHR-D-01`, `06` | Emit `pickup.collected`/`cancelled` outbox events; restock auto-notify; mark-read | M | Outbox, `Notification` | Kafka receives pickup outcomes; notify triggers |
| 8 | `SHR-C-10` | Lightweight FastAPI in-memory/sliding-window rate limiter for auth & events | M | FastAPI middleware | Burst abuse returns `429` |
| 9 | QA Gate | Playwright E2E + React Testing Library specs for B2C/B2B/Admin critical journeys | L | `stockali_frontend` | Automated UI E2E suite passes |

## Phase 3 — Advanced Release (`P2`, Operational Depth & Automation)
- `B2C-E-04` normalized unit-price comparison, `B2C-J-01` region-scoped trends, `B2B-F-05` `PriceHistory` append-only log, `B2B-E-05/09` batch edit + expiry notification hook, `B2B-I-07/08` MOQ & storage capacity caps, `B2B-L-17` post-discount 7-day lift tracker, `B2B-O-09/16` avg prep time & dashboard category filter, `BD-C-08` scheduled `batch_analytics.py` + forecast cron, `SHR-C-11` 365-day event retention purge.

## Phase 4 — Optional Future Expansion (`P3`, Deferred Outside Current Budget)
- `STK-03` Native Flutter mobile app (consumes existing `/api/v1/*` contracts).
- `B2C-A-02`, `B2C-L-07..10`, `SHR-D-07` External FCM/Twilio SMS/SMTP gateway.
- `B2C-F-11` Customer reviews with moderation; `B2B-L-05` empirical price-elasticity model.
- **Explicitly Rejected:** `STK-07` Redis (rejected under `3.718 GiB` Docker RAM constraint; current footprint is `~2.02 GiB`).

## Resource & Risk Summary
- **Estimated Effort**: Phase 1 (`~2–3 days`), Phase 2 (`~3–4 days`), Phase 3 (`~4–5 days`).
- **Top Delivery Risks**: (1) Breaking existing seeded tests during `owner_user_id` migration (mitigate by backfilling seeded stores to `retailer1`); (2) Exceeding `3.718 GiB` Docker RAM if Redis or extra containers are added (mitigate by keeping 7-container footprint).
