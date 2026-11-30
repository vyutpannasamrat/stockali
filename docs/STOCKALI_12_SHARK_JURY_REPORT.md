# STOCKALI — Twelve-Shark Independent Jury Report

**Repository:** `C:\STOCKALI` | **Audited HEAD:** `9889fb2` | **Requirement Ledger:** `458` Atomic Requirements

---

## Part 1 — Independent Assessments of the Twelve Specialists

### Shark 1 — Chief Product Officer
- **Strengths**: Clear two-sided local commerce loop (search → compare → store-specific pickup list → pay at store) plus genuine demand-signal research (`F0`–`F3`).
- **Gaps**: Customer cannot edit/remove items on a draft shopping list (`B2C-G-05/06`) or cancel a submitted pickup (`B2C-G-15`), and `B2C-A-02` OTP is demo-only.
- **Verdict**: Strong MVP/V3 core; complete the P0/P1 shopping-list loop before adding any new analytics.

### Shark 2 — Customer Experience and UX Architect
- **Strengths**: Explicit freshness (`>48h` stale), `comparison_coverage_count` honesty, `pay_at_store` clarity, and zero-PII trends.
- **Gaps**: 19 Next.js routes currently split customer and retailer workflows across too many top-level pages; mobile pickup tracking and inline substitution accept/reject need tighter state feedback (loading/empty/error states).
- **Verdict**: Consolidate navigation into role-specific shells (Discover / Nearby / My Lists / Activity / Account for B2C).

### Shark 3 — Retail Operations Expert
- **Strengths**: `retailer/operations` covers batches/FEFO, stock movements with mandatory reasons, pricing floor warnings, restock categories, and smart discounts with manual approval.
- **Gaps**: Retailer cannot see live `current_stock` inline on each pickup request item (`B2B-N-03`), `reserved_stock` is not auto-synced when accepting/cancelling pickups (`B2B-D-13`), and individual product editing (`B2B-C-09`) / listing pause (`B2B-D-15`) lack dedicated quick actions.
- **Verdict**: Fix pickup stock visibility and reservation sync immediately; keep daily operations keyboard-friendly in one Pickup Desk.

### Shark 4 — Principal Software Architect
- **Strengths**: Clean FastAPI modular routers (15 modules), Alembic `0005`, transactional `outbox_events` with Apicurio schema validation, and PostgreSQL row-level locking (`SELECT ... FOR UPDATE`) added in `9889fb2`.
- **Gaps**: `User` and `Store` lack `owner_user_id` (all `retailer`-role users share access to all stores); `StoreStaff.permissions_json` is persisted but not enforced via FastAPI dependency; `PriceRecord` updates in-place without append-only history.
- **Verdict**: Add `owner_user_id` + `StoreStaff.user_id` migration (`0006`) as the #1 architectural P0 fix.

### Shark 5 — Security and Privacy Specialist
- **Strengths**: `401`/`403` RBAC, cross-customer isolation (`404` on foreign lists), 5-way concurrent duplicate submit `409`, 2-way concurrent reservation `409`, CSV validation `400`/`413`, zero secret leakage, SHA-256 pseudonymized GraphX sessions, and immutable `audit_logs`.
- **Gaps**: Cross-retailer tenant isolation (`B2B-A-02`), unenforced staff permissions (`B2B-A-08`), suspended stores still visible in B2C search (`ADM-A-04`), and no API rate-limiting middleware (`SHR-C-10`).
- **Verdict**: Do not ship multi-retailer production without `owner_user_id` isolation and suspended-store filtering.

### Shark 6 — Data Science Lead
- **Strengths**: Live SQL-backed ABC-XYZ segmentation, inventory turnover, estimated unmet demand, anomaly detection, and strict separation of observed sales vs estimated unmet demand.
- **Gaps**: Discount price-response scenarios (`B2B-L-05`) use a heuristic rather than an empirical elasticity model; post-discount realized lift (`B2B-L-17`) is not yet tracked.
- **Verdict**: Keep heuristic labeling explicit; add post-discount 7-day lift comparison in Advanced release.

### Shark 7 — Machine Learning Researcher
- **Strengths**: Rolling-origin CV (`4` folds, `seed=42`), strict `F0`–`F3` tier isolation, `WAPE`/`MASE` + bootstrap CIs, and real-world Kaggle M5 `F0` benchmark (`is_synthetic=False`).
- **Gaps**: Stored `model_experiments` honestly show `F0+` (`38.85%` XGBoost / `39.13%` LightGBM) beats `F0` (`41.28%`/`41.27%`), while `F2`/`F3` (`39.00%`–`39.22%`) do **not** beat `F0+` on the current synthetic seed. Forecasting/retraining are manual rather than scheduled.
- **Verdict**: Preserve honest reporting; never claim `F2`/`F3` uplift until real/richer signal data demonstrates it.

### Shark 8 — Big Data Architect
- **Strengths**: Kafka KRaft `3.8.1`, Apicurio `2.6.2.Final` (6 schemas + DLQ), MinIO Bronze/Silver/Gold, Spark `4.3.0` batch & Structured Streaming with `event_id` dedup + 10-min watermark, `100%` PostgreSQL reconciliation (`23,780` rows), and Scala `2.13.18` GraphX (`80,374`V/`80,448`E in `customer-interest`).
- **Gaps**: Single-node `local[2]` execution; `product-association` is session co-occurrence (not POS basket); `pickup.collected`/`cancelled` outcomes are not yet streamed to Kafka on retailer transition (`SHR-C-08`).
- **Verdict**: Connect `SHR-C-08` pickup outcome events and schedule `batch_analytics.py` so reconciliation stays fresh automatically.

### Shark 9 — QA and Reliability Engineer
- **Strengths**: `30/30` backend `pytest` tests passing (including real `asyncio.gather` concurrency tests), `0` TypeScript errors, live Chromium verification across 6 routes.
- **Gaps**: Only 2 Vitest smoke tests exist in `frontend/`; several secondary endpoints (`alternate_names`, substitution accept/reject, customer cancel) lack dedicated regression tests.
- **Verdict**: Add Playwright E2E + React Testing Library specs for core B2C/B2B/Admin journeys.

### Shark 10 — Mobile Product Architect
- **Strengths**: Clean FastAPI OpenAPI v1 contracts ready for any mobile client; responsive Next.js 15 web works on mobile viewports.
- **Gaps**: `STK-03` (Flutter mobile app) is `NOT IMPLEMENTED`. Responsive web does **not** satisfy native push (`FCM`) or offline barcode scanning.
- **Verdict**: Keep Next.js 15 responsive web for Core release; build Flutter shell consuming the same `/api/v1/*` contracts only in Optional Expansion.

### Shark 11 — COO and Delivery Strategist
- **Strengths**: Full 7-container stack runs inside `~2.02 GiB / 3.718 GiB` Docker RAM limit without Redis.
- **Gaps**: 63 `PARTIALLY IMPLEMENTED` items and 13 `NOT IMPLEMENTED` items must be triaged ruthlessly by `P0` -> `P1` -> `P2` -> `P3`.
- **Verdict**: Reject Redis (`STK-07`) and Flutter (`STK-03`) for Core release; execute P0 multi-tenancy + reservation sync first.

### Shark 12 — Investor and Commercial Strategist
- **Strengths**: Solving *"Is it actually in stock nearby right now?"* with `pay_at_store` zero-commission friction + local unmet-demand intelligence is a genuine kirana wedge.
- **Gaps**: Retailers will churn if customer pickup requests fail due to stale stock or missing reservation sync, or if sponsored highlights blur into organic trust badges.
- **Verdict**: Trust (freshness, `is_sponsored` separation, reliable pickup confirmation) is the commercial moat.

---

## Part 2 — Mandatory Debates & Resolutions

| Debate | Competing Positions | Evidence & Rejected Alternative | Final Resolution |
|---|---|---|---|
| **1. Completeness vs Deadline** | *Shark 11/12*: Ship Core P0/P1 first vs *Shark 9*: Zero open gaps | 458 atomic reqs; 13 are P3/optional. *Rejected:* Rebuilding all 13 P3 items before Core release. | Keep all 458 in ledger; gate Core release on P0/P1 closure, schedule P2/P3 in Advanced/Optional. |
| **2. Convenience vs Inventory Accuracy** | *Shark 2*: Show exact counts everywhere vs *Shark 3/5*: Hide raw counts if stale | `store_products.updated_at` >48h stale flag + `unconfirmed` state exist. *Rejected:* Showing raw numbers without freshness. | Always pair reported qty with `updated_at` freshness + `stale (>48h)` warning; distinguish from shop-confirmed pickup qty. |
| **3. ML Automation vs Retailer Control** | *Shark 7*: Auto-publish discounts/restocks vs *Shark 3/12*: Manual approval | `B2B-L-16` explicitly requires retailer approval; expired goods must never sell. *Rejected:* Auto-publishing discounts. | ML recommends with plain-language `reason` + margin floor; retailer must explicitly Accept/Adjust/Reject. |
| **4. Native Flutter vs Responsive Web** | *Shark 10*: Flutter is in Section 6 vs *Shark 11*: Next.js covers mobile web | Zero Flutter code exists (`STK-03 = NOT IMPLEMENTED`). *Rejected:* Claiming Next.js satisfies Flutter. | Record `STK-03` honestly as `NOT IMPLEMENTED`; ship responsive Next.js for Core, defer Flutter to Optional Expansion. |
| **5. ML Sophistication vs Practical Value** | *Shark 7*: Add deep learning/transformers vs *Shark 6/11*: Keep 5 interpretable models | Stored `model_experiments` show LightGBM/XGBoost + Croston/SBA already benchmarked; RAM is `3.718 GiB`. *Rejected:* Adding new ML frameworks. | Retain existing 5 models; focus on richer real signal collection and honest `F0+` vs `F2` reporting. |
| **6. Big Data Infra vs Business Outcomes** | *Shark 8*: Keep Spark/GraphX vs *Shark 3/12*: Connect to real decisions | Kafka/Spark/GraphX work, but `SHR-C-08` pickup outcomes aren't streamed & `batch_analytics.py` is manual. *Rejected:* Leaving pipelines disconnected. | Keep existing stack (no new infra), wire `SHR-C-08` and schedule `batch_analytics.py`. |
| **7. Security vs Delivery Speed** | *Shark 5*: Block release until `owner_user_id` + staff guards vs *Shark 11*: Ship single-tenant demo | `test_security_acceptance.py` proves customer isolation & concurrency, but `User`/`Store` lacks `owner_user_id`. *Rejected:* Ignoring multi-tenancy. | Make `owner_user_id`, staff permission dependency, and `reserved_stock` atomic sync **mandatory P0 release blockers**. |
| **8. Monetization vs Customer Trust** | *Shark 12*: Monetize featured slots vs *Shark 2/5*: Strict sponsored labels | `store_highlights.is_sponsored` + `comparison_coverage_count` implemented. *Rejected:* Blending paid placements into organic results. | Enforce `[Sponsored]` pill + `comparison_coverage_count` on all price claims. |
| **9. Data Collection vs Privacy** | *Shark 6/7*: Capture rich user behavior vs *Shark 5*: Zero individual search exposure | `customer_events` uses `sess_<12hex>` SHA-256; GET `/products` never mutates DB. *Rejected:* Exposing customer search logs to retailers. | Aggregate-only retailer analytics + explicit event beacons + 365d retention purge policy. |
| **10. Ideal UX vs Implementation Cost** | *Shark 2*: Redesign 19 pages from scratch vs *Shark 4/11*: Incremental nav consolidation | 19 pages render with 0 TS/console errors. *Rejected:* Full frontend rewrite. | Preserve existing visual identity & pages; consolidate navigation menus and add missing P0/P1 inline actions. |
