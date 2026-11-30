# STOCKALI — Master Feature Acceptance Plan

**Repository:** `C:\STOCKALI` | **Audited Git HEAD:** `9889fb2` | **Authoritative Ledger:** [STOCKALI_MASTER_FEATURE_ACCEPTANCE.csv](file:///C:/STOCKALI/docs/STOCKALI_MASTER_FEATURE_ACCEPTANCE.csv)

## 1. Executive Summary & Reconciled Requirement Counts
Every individual bullet and independently testable nested requirement from the complete 22-page **STOCKALI — Complete Feature List** (`Sections 1–6`) was extracted into an atomic 458-row ledger without merging distinct capabilities:

| Final Status | Count | Share | Notes |
|---|---:|---:|---|
| **IMPLEMENTED & VERIFIED** | **381** | 83.2% | Backed by PostgreSQL/PostGIS, FastAPI, Next.js 15, Spark/GraphX, ML, and passing tests |
| **PARTIALLY IMPLEMENTED** | **63** | 13.8% | Core flow works; specific sub-capabilities (e.g. `owner_user_id` multi-tenancy, draft item edit/delete, staff permission guard, reserved stock sync, auto-notifications) remain incomplete |
| **DEMO / SIMULATED** | **1** | 0.2% | `B2C-A-02` Phone/email verification (`[DEMONSTRATION]` OTP `123456`, no external SMS/SMTP gateway) |
| **BLOCKED** | **0** | 0.0% | No external blockers |
| **NOT IMPLEMENTED** | **13** | 2.8% | Optional customer reviews (`B2C-F-11`), pickup/price-drop/nearby-alt/saved-item alerts, external Push/SMS (`B2C-L-06..10`, `SHR-D-07`), supplier delivery log (`B2B-K-03`), bulk prices (`B2B-F-04`), category expiry rules (`B2B-E-13`), Flutter mobile app (`STK-03`), Redis (`STK-07`) |
| **UNVERIFIED** | **0** | 0.0% | All 458 items audited against actual repository & runtime |
| **Total Extracted Requirements** | **458** | **100.0%** | **Reconciled:** `381 + 63 + 1 + 0 + 13 + 0 = 458` |

> **Scope Boundary:** Later V3 architectural additions (Kafka KRaft `3.8.1`, Apicurio `2.6.2.Final`, MinIO Bronze/Silver/Gold, Spark `4.3.0` Structured Streaming, Scala `2.13.18` GraphX) are preserved and operational, while the original specification remains the primary acceptance authority.

---

## 2. Section-by-Section Inventory, Gaps & Acceptance Criteria

### Section 1 — B2C Customer Portal (`B2C-A` to `B2C-L`, 146 Requirements)
- **Implemented & Verified**: Auth (`B2C-A-01`), profile/location/radius/saved locations (`B2C-A-03..10`), read-only search by name/brand/model/barcode/typo/categories/filters/sort (`B2C-B-01..12, 14..19, 21`), PostGIS nearby store discovery (`B2C-C-01..10`), stock status & 48h stale freshness (`B2C-D-01..09, 11`), price comparison with coverage count (`B2C-E-01..03, 05..12`), store profile (`B2C-F-01..10`), store-specific shopping list creation/submit with `pay_at_store` (`B2C-G-01..04, 07..14, 16`), pickup lifecycle (`B2C-H-01..05, 07..10`), OOS notify-me (`B2C-I-01..04, 06, 08..09`), local trends (`B2C-J-01..04, 06..09`), highlights (`B2C-K-01..08`), core in-app notifications (`B2C-L-01, 02, 05`).
- **Key Gaps & Remediation**:
  - `B2C-G-05`, `B2C-G-06` (**P1, S**): Add `PATCH /api/v1/customer/shopping-lists/{id}` and `DELETE /api/v1/customer/shopping-lists/{id}/items/{item_id}` for in-place draft list editing before submit.
  - `B2C-G-15` (**P1, S**): Add `POST /api/v1/customer/pickups/{id}/cancel` allowing customer cancellation while `status in ('submitted', 'accepted')`.
  - `B2C-D-10` (**P1, S**): Add explicit UI/API confirmation gate when a list contains `unconfirmed` items.
  - `B2C-E-04` (**P2, S**): Compute normalized unit price (e.g., per 100g / 100ml) in `GET /api/v1/products/compare`.
  - `B2C-A-02` (**P1, M**): Retained as `[DEMONSTRATION]` OTP `123456` until SMTP/SMS provider is configured.
  - `B2C-F-11`, `B2C-H-06`, `B2C-I-07`, `B2C-L-06..10` (**P3**): Deferred to Advanced/Optional Expansion.

### Section 2 — B2B Retailer Portal (`B2B-A` to `B2B-P`, 213 Requirements)
- **Implemented & Verified**: Business account (`B2B-A-01`), verification docs & history (`B2B-A-04..06, 09..12`), full retailer dashboard (`B2B-B-01..15`), catalog add/search/CSV export (`B2B-C-01, 02, 04..07, 11, 12, 15, 16`), atomic stock movements with `FOR UPDATE` & `409` over-sell protection (`B2B-D-01..09, 14, 16, 17`), FEFO batches & expired separation (`B2B-E-01..04, 07, 08, 10, 11, 14`), pricing & margin floor warnings (`B2B-F-01..03, 06, 07, 09, 10`), customer demand intelligence (`B2B-G-01..14`), demand-driven restock alerts (`B2B-H-01..10`), restock recommendation engine (`B2B-I-01..06, 09..15`), custom restock categories (`B2B-J-01..04, 06, 08`), smart discounts with manual approval & never-expired guard (`B2B-L-01..16, 18`), store highlights (`B2B-M-01..12`), pickup order management (`B2B-N-01, 02, 04..14, 16, 17`), performance analytics (`B2B-O-01..08, 10..15`), core notifications (`B2B-P-01, 04, 05, 07, 10, 11, 13, 14`).
- **Key Gaps & Remediation**:
  - `B2B-A-02` (**P0, L**): Add `owner_user_id` on `stores` + `POST /api/v1/retailer/stores` for true cross-retailer multi-tenant store isolation.
  - `B2B-A-08` (**P0, M**): Enforce `StoreStaff.permissions_json` in a `require_store_permission()` FastAPI dependency.
  - `B2B-D-13` (**P0, M**): Add `reserved_stock` on `store_products` and atomically reserve/release stock on pickup accept/cancel/collect.
  - `B2B-C-03, 09, 10` (**P1, S**): Add canonical product link, `PATCH /api/v1/retailer/catalog/{id}`, and `PATCH /api/v1/retailer/listings/{id}/active`.
  - `B2B-N-03, 07` (**P1, S**): Join live `current_stock` into `GET /api/v1/retailer/pickups` and recalculate `estimated_total` on `item_updates`.

### Section 3 — Shared Services (`SHR-A` to `SHR-E`, 45 Requirements)
- **Implemented & Verified**: Canonical catalog, PostGIS distance, read-only GET search + explicit outbox events (`inventory-event-v1` validated), trust badges, freshness, and audit logs.
- **Key Gaps**: `SHR-C-08` (**P1, S**) emit Kafka `pickup.collected`/`pickup.cancelled` outbox event on retailer status transition; `SHR-C-10` (**P1, M**) add API rate-limiting middleware; `SHR-D-01, 04, 06` (**P1, S**) wire restock/low-stock auto-notifications and mark-as-read endpoint.

### Section 4 — Admin Portal (`ADM-A`, 14 Requirements)
- **Implemented & Verified**: Admin RBAC (`403` for non-admin), verification review, suspend/reinstate, moderation, stale inventory, suspicious activity, support queue, platform analytics, settings, and immutable `audit_logs`.
- **Key Gaps**: `ADM-A-04` (**P0, S**) filter suspended stores out of B2C `/products` and `/stores/nearby`; `ADM-A-05, 06, 07` (**P2**) add category merge and duplicate merge actions.

### Section 5 & 6 — Data Science, ML, Big Data & Stack (`DS-A`, `ML-B`, `BD-C`, `STK`, 43 Requirements)
- **Implemented & Verified**: ABC-XYZ, turnover, lost demand, anomalies, 5 ML models (`Seasonal Naive`, `Croston`, `SBA`, `XGBoost`, `LightGBM`) across `F0`–`F3` + real Kaggle M5 `F0` (`is_synthetic=False`), Spark `4.3.0` batch & streaming, Kafka, Apicurio, MinIO, Next.js 15, FastAPI, PostgreSQL 16 + PostGIS.
- **Honest Research & Stack Notes**:
  - `ML-B-01`: On stored `model_experiments`, `F0+` (`38.85%` XGBoost / `39.13%` LightGBM) outperforms `F0` (`41.28%` / `41.27%`), whereas `F2`/`F3` (`39.00%`–`39.22%`) do not beat `F0+` on the current synthetic seed.
  - `BD-C-08, 09` (**P2/P3**): Forecasting and retraining are on-demand; add lightweight scheduler in Advanced release.
  - `STK-03` (**P3, XL**): Flutter mobile app is `NOT IMPLEMENTED` (responsive Next.js 15 web app delivered).
  - `STK-07` (**P3, M**): Redis is `NOT IMPLEMENTED` (intentionally omitted to stay within the `3.718 GiB` Docker RAM budget).

---

## 3. Master Acceptance Gates (Core vs Advanced)
1. **Core Release Gate (`P0` + `P1`)**: Zero cross-customer or cross-retailer data leakage, `owner_user_id` + staff permissions enforced, atomic `reserved_stock` on pickup accept/cancel, suspended stores hidden from B2C, draft shopping list edit/delete/cancel, and all `pytest` + `tsc` + Playwright E2E checks passing.
2. **Advanced Release Gate (`P2`)**: Automated restock/expiry/low-stock notification triggers, `PriceHistory` append-only log, scheduled forecast refresh, normalized unit-price comparison, and API rate limiting.
3. **Optional Expansion (`P3`)**: Flutter mobile app, external FCM/Twilio SMS/OTP, customer reviews with moderation, empirical price-elasticity model.
