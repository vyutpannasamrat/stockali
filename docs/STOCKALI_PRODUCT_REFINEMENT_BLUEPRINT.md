# STOCKALI — Complete Product Refinement, Feature Engineering & Implementation Blueprint

**Project:** STOCKALI — Demand-Aware Local Commerce & Retail Intelligence Platform (BTech CSE Data Science Capstone)  
**Repository:** `C:\STOCKALI` | **Base Commit:** `9889fb2` + **Verified Phase 1–4 Hardening (`0006`)**  
**Docker Memory Budget:** `~2.02 GiB / 3.718 GiB` (7 containers: `db`, `backend`, `frontend`, `minio`, `kafka`, `apicurio`, `spark` `local[2]`)

---

## Deliverable 1 — Complete Feature Inventory
The authoritative 458-row atomic inventory is maintained in [STOCKALI_MASTER_FEATURE_ACCEPTANCE.csv](file:///C:/STOCKALI/docs/STOCKALI_MASTER_FEATURE_ACCEPTANCE.csv), covering every bullet and nested requirement across Sections 1–6:
- **IMPLEMENTED & VERIFIED**: **379** (82.8%)
- **PARTIALLY IMPLEMENTED**: **64** (14.0%)
- **DEMO / SIMULATED**: **1** (`B2C-A-02` OTP `123456`)
- **NOT IMPLEMENTED**: **13** (2.8%)
- **UNVERIFIED**: **1** (`B2C-B-05` dedicated `alternate_names` test)
- **BLOCKED**: **0**
- **Total**: **458** (100% reconciled)

---

## Deliverable 2 — Feature Improvement Report (By Domain)
| Domain | Current Implementation | Identified Weakness | Proposed Improvement & Acceptance Criteria | Priority |
|---|---|---|---|---|
| **B2C Account & Search (`1.A–1.B`)** | JWT auth, profile/location/radius, read-only search + autocomplete + typo tolerance | `B2C-A-03` i18n partial; `B2C-B-05` `alternate_names` lacks dedicated test; `B2C-B-13` recent searches client-only | Add `alternate_names` pytest; optional `next-intl` dictionary; persist opt-in recent searches | P1/P2 |
| **B2C Discovery, Availability & Compare (`1.C–1.F`)** | PostGIS `ST_DWithin`, `>48h` stale flag, suspended stores filtered, `comparison_coverage_count` | `B2C-E-04` normalized unit price (per 100g/ml) not computed; `B2C-D-10` unconfirmed warning gate soft | Compute `unit_price_normalized` in `/compare`; enforce explicit warning before submitting unconfirmed items | P1/P2 |
| **B2C Shopping Lists & Pickup (`1.G–1.H`)** | Draft `POST`/`PATCH`/`DELETE item`, `FOR UPDATE` 409 dedup, `pay_at_store`, cancel + substitution response | Frontend substitution accept/reject modal and `estimated_total` live preview can be tighter | Add inline substitution Accept/Reject buttons + live confirmed total in `/shopping-lists` | P1 |
| **B2C Notify & Trends (`1.I–1.L`)** | Store-scoped `RestockRequest`, auto-notify on `0 -> >0` restock, `trends`, `highlights`, mark-read | `B2C-J-01` trends not area-filtered; `B2C-I-05` store acknowledgement badge indirect | Add `?region=`/`lat`/`lon` filter on `/trends` and `acknowledged` flag on active alerts | P2 |
| **B2B Auth, Staff & Store Ops (`2.A–2.F`)** | `Store.owner_id` + `StoreStaff.user_id` + `require_store_access()`, atomic `reserved_stock`, `PriceHistory`, FEFO batches | `B2B-D-11/12` `max_stock_level` / `safety_stock` not split; `B2B-E-05/06` batch edit & `batch_id` FK on movements missing; `B2B-C-08` image upload | Add `PATCH /batches/{id}`, optional `batch_id` on `StockMovement`, MinIO image upload validation, `safety_stock` & `max_stock_level` | P2 |
| **B2B Demand, Restock & Discounts (`2.G–2.P`)** | Aggregated demand, custom restock categories, smart discounts (manual approval, never expired), inline `available_stock` in Pickup Desk | `B2B-I-07/08` MOQ/storage cap missing; `B2B-L-17` post-discount 7d lift not computed; `B2B-O-09` `avg_prep_minutes` missing | Add `moq`, `avg_prep_minutes` from `status_history_json`, post-discount lift tracker, and category filter on `/dashboard` | P2 |
| **Admin & Shared (`3–4`)** | Admin RBAC, verification queue, suspend/reinstate, `duplicates/merge`, `AuditLog`, rate limiting | `ADM-A-05` category rename/merge CRUD missing; `SHR-C-11` 365d retention purge not scheduled | Add admin category merge endpoint + lightweight retention purge job | P2 |
| **ML, DS & Big Data (`5.A–5.C`)** | `F0`–`F3` rolling-origin CV, Kaggle M5 (`is_synthetic=False`), Spark `4.3.0` (`local[2]`), Scala `2.13` GraphX, Kafka + Apicurio | `BD-C-08/09` `batch_analytics.py` & forecast refresh run on-demand rather than scheduled | Add lightweight container cron/APScheduler hook for daily `batch_analytics.py` & forecast refresh | P2 |

---

## Deliverable 3 — Improved Product Specification (Consolidated Invariants)
1. **Eight-State Inventory Accounting**: Separate `physical_stock` (`current_stock`), `reserved_stock` (active accepted/packing/ready pickups), `sellable_stock = current_stock - reserved_stock`, and movement-tracked `damaged`, `expired`, `missing`, `returned`, `unavailable` quantities.
2. **Pickup State Machine**: `submitted -> accepted -> packing -> ready -> collected` (terminal) or `declined | cancelled | expired` (terminal). Reserve `reserved_stock` **once** on `accepted`/`packing`/`ready`; deduct `current_stock` + release `reserved_stock` **once** on `collected`; release `reserved_stock` **once** on `declined`/`cancelled`/`expired`. **Zero in-app payments** (`pay_at_store` enforced).
3. **Truthful Signal & Comparison Rules**: Never equate search/view/notify intent with realized sales; never claim area-wide lowest price without `comparison_coverage_count`; always flag `>48h` stale inventory.

---

## Deliverable 4 — UX Improvement Blueprint
See [STOCKALI_UX_BLUEPRINT.md](file:///C:/STOCKALI/docs/STOCKALI_UX_BLUEPRINT.md) for the role-separated navigation (**Discover / Nearby / My Lists / Activity & Account** for B2C; **Overview / Pickup Desk / Inventory & Batches / Catalogue & Pricing / Demand & Replenishment / Promotions & Analytics / Store & Staff** for B2B; **Admin**; **Research Lab / Observatory / Graph Explorer**), availability confidence badges, and loading/empty/error states.

---

## Deliverable 5 — Technical Architecture Recommendations
See [STOCKALI_TECHNICAL_IMPLEMENTATION_BLUEPRINT.md](file:///C:/STOCKALI/docs/STOCKALI_TECHNICAL_IMPLEMENTATION_BLUEPRINT.md): preserve the 7-container stack (`Next.js 15`, `FastAPI`, `PostgreSQL 16 + PostGIS`, `Kafka KRaft`, `Apicurio`, `MinIO`, `Spark 4.3.0 local[2]`, `Scala 2.13 GraphX`), keeping PostgreSQL as the sole transactional truth and `outbox_events` + Apicurio as the reliable event bridge.

---

## Deliverable 6 — Database Improvement Plan
- **Applied (`0006`)**: `store_staff.user_id`, `store_products.reserved_stock` (`CHECK >= 0` & `<= current_stock`), `pickup_requests.stock_reserved` & `stock_released`, `price_history` append-only table.
- **Recommended Next Minimal Migration (`0007`, P2)**: `store_products.safety_stock`, `store_products.max_stock_level`, `stock_movements.batch_id` (nullable FK), `custom_restock_categories.moq`. Never alter historical migrations `0001`–`0006`.

---

## Deliverable 7 — Implementation Roadmap
See [STOCKALI_IMPLEMENTATION_ROADMAP.md](file:///C:/STOCKALI/docs/STOCKALI_IMPLEMENTATION_ROADMAP.md): Phase 1 (`P0`) & core Phase 2/3 (`P1`) backend/migration items are now implemented and verified; remaining work focuses on **Playwright E2E tests**, **P2 operational completeness** (unit price normalization, `avg_prep_minutes`, scheduled Spark/forecast refresh, category expiry rules), and **Academic Capstone Documentation** (`Phase 7`).

---

## Deliverable 8 — Testing & Quality Plan
- **Backend**: `pytest tests/ -v` (`32` tests covering unit, API, RBAC, concurrency, outbox/Kafka/Apicurio, Spark reconciliation, GraphX, and ML reproducibility).
- **Frontend**: `npx tsc --noEmit` (`0` errors), `npx vitest run` (`2` smoke tests), plus planned **Playwright E2E** suite covering the full 12-step Customer -> Retailer -> Collection journey and Admin verification/suspension.

---

## Deliverable 9 — Academic & Viva Improvement Plan
1. **Central Research Question**: Present stored `model_experiments` honestly — `F0+` (`38.85%` XGBoost / `39.13%` LightGBM WAPE) improves substantially over sales-only `F0` (`41.28%` / `41.27%`), while `F2`/`F3` (`39.00%`–`39.22%`) do not outperform `F0+` on the current synthetic seed, alongside real-world Kaggle M5 `F0` benchmarks (`is_synthetic=False`, `43.97%` LightGBM).
2. **Viva Defense**: Prepare live walkthroughs of (a) concurrent `FOR UPDATE` pickup reservation, (b) outbox -> Apicurio -> Kafka -> Spark Silver dedup -> Gold reconciliation, (c) GraphX `80,374`-vertex pseudonymized `customer-interest` network, and (d) all 28 academic report chapters grounded in real repository metrics.

---

## Deliverable 10 — Decision Register
| Decision | Classification | Technical Justification |
|---|---|---|
| `owner_id` multi-tenancy, `StoreStaff` permissions, `reserved_stock`, suspended-store filtering | **MUST IMPLEMENT** (Done in `0006`) | P0 security & transactional integrity blockers |
| Draft shopping-list edit/delete, customer cancel, `PriceHistory`, `duplicates/merge` | **MUST IMPLEMENT** (Done) | P1 core B2C/B2B/Admin completeness |
| Playwright E2E suite, `unit_price_normalized`, `avg_prep_minutes`, scheduled Spark refresh, `0007` (`safety_stock`/`moq`) | **SHOULD IMPROVE** | Closes P1 QA coverage & P2 operational polish |
| `next-intl` full UI translation, MinIO product image upload, `B2B-L-17` post-discount lift | **OPTIONAL** | Enhances polish if time remains after E2E & academic report |
| Native Flutter app (`STK-03`), external SMS/FCM (`B2C-A-02`, `SHR-D-07`), customer reviews (`B2C-F-11`) | **DEFER** | Out of scope for web capstone; documented honestly as simulated/deferred |
| Redis (`STK-07`), Kubernetes, multi-node Spark, in-app payment checkout | **DO NOT IMPLEMENT** | Violates `3.718 GiB` Docker RAM budget or explicit `pay_at_store` spec rule |
