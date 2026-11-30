# STOCKALI — Final Executive Jury Verdict

**Audited Git HEAD:** `9889fb2` | **Total Atomic Requirements:** `458` (`381` Verified, `63` Partial, `1` Demo, `13` Not Implemented, `0` Blocked, `0` Unverified)

---

### 1. What should STOCKALI become?
A trust-first local commerce & retail intelligence platform where nearby shoppers verify real-world stock freshness and prices, submit `pay_at_store` pickup lists without in-app checkout friction, and local retailers turn unmet demand (`oos_search`, `notify-me`) into disciplined restock and clearance decisions.

### 2. What are its strongest differentiators?
- **Honest availability language** (distinguishing reported stock, `>48h` stale stock, unconfirmed stock, and shop-confirmed pickup quantities).
- **Zero-commission `pay_at_store` pickup workflow** with explicit customer consent on substitutions.
- **Rigorous ML research separation** (`F0`–`F3` signal tiers, rolling-origin CV, real Kaggle M5 `is_synthetic=False` benchmarking, and explicit `[SYNTHETIC]` disclaimers).

### 3. What features are missing?
13 `NOT IMPLEMENTED` items (`B2C-F-11` optional reviews, `B2C-H-06` pickup reminders, `B2C-I-07` nearby alternative alerts, `B2C-L-06..10` & `SHR-D-07` external push/SMS/price-drop alerts, `B2B-E-13` category expiry rules, `B2B-F-04` bulk price updates, `B2B-K-03` supplier delivery trend log, `STK-03` Flutter mobile app, `STK-07` Redis) plus 63 `PARTIALLY IMPLEMENTED` sub-capabilities.

### 4. What existing features need improvement?
- **P0**: Multi-tenant `owner_user_id` store isolation (`B2B-A-02`), enforced `StoreStaff` permissions (`B2B-A-08`), atomic `reserved_stock` tracking (`B2B-D-13`), and suspended-store filtering in B2C search (`ADM-A-04`).
- **P1**: Draft shopping-list edit/delete (`B2C-G-05/06`), customer pickup cancel (`B2C-G-15`), inline `current_stock` in Pickup Desk (`B2B-N-03`), `SHR-C-08` pickup outcome Kafka events, and Playwright E2E coverage.

### 5. What should be built first?
Execute **Phase 1 (`P0`)** (`0006` migration for `owner_user_id`, `store_staff.user_id`, `reserved_stock` + suspended-store B2C filter), followed immediately by **Phase 2 (`P1`)** customer list edit/cancel and retailer pickup stock visibility.

### 6. What should be deferred?
External SMS/SMTP/Push gateways (`B2C-A-02`, `SHR-D-07`), Flutter mobile app (`STK-03`), optional customer reviews (`B2C-F-11`), empirical price-elasticity modeling (`B2B-L-05`), and automated periodic ML retraining (`BD-C-09`).

### 7. What should not be built?
- **In-app payment checkout** (explicitly prohibited by specification).
- **Redis container** (unnecessary within `3.718 GiB` RAM budget).
- **Duplicate dashboards** or **silent discount auto-publishing**.

### 8. What is the ideal customer experience?
4-item navigation (**Discover**, **Nearby**, **My Lists**, **Activity & Account**) guiding `Search -> Compare -> Store Profile -> Build List -> Submit (pay_at_store) -> Track/Substitute -> Collect`, with clear freshness and coverage badges.

### 9. What is the ideal retailer experience?
Task-first daily operations (**Overview**, **Pickup Desk**, **Inventory & Batches**, **Catalogue & Pricing**, **Demand & Replenishment**, **Promotions & Analytics**, **Store & Staff**) keeping ML metrics (`WAPE`/`MASE`) and Big Data (`Spark`/`GraphX`) in separate Intelligence/Observatory views.

### 10. What is the recommended technical architecture?
Preserve the existing 7-container stack (`PostgreSQL 16 + PostGIS`, `FastAPI`, `Next.js 15`, `Kafka KRaft`, `Apicurio`, `MinIO`, `Spark 4.3.0` + `Scala 2.13 GraphX`), adding only Alembic migration `0006` for multi-tenancy, `reserved_stock`, and `price_history`.

### 11. What are the highest risks?
1. Cross-retailer data access until `owner_user_id` is enforced.
2. Inventory overselling until `reserved_stock` is atomically tied to pickup acceptance.
3. Overstating `F2`/`F3` ML uplift (currently `F0+` beats `F2`/`F3` on the seeded synthetic dataset).

### 12. Final jury strategy recommendation
Freeze new feature expansion, execute the 3 **P0** security/data-integrity fixes (`Phase 1`) and 6 **P1** workflow completions (`Phase 2`) on the existing stack, verify with concurrent `pytest` + Playwright E2E, and treat Phase 3/4 items as post-capstone expansion.
