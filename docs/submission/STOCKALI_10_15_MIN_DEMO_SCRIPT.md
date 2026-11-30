# STOCKALI — 10–15 Minute Live Demonstration Script

> **Note:** Sign in using the local demo accounts (`customer1`, `retailer1`, `admin1`) with your `.env` `SEED_DEMO_PASSWORD`.

## Part 1: Customer Journey (Light Operational Mode — 3 min)
1. **Nearby Store Discovery (`/map`):** Sign in as `customer1`. Select **Bengaluru** (or **Hyderabad**) preset; show default `15 km` radius returning nearby synthetic stores, then adjust slider from `2 km` to `25 km` and filter by store type (`Kirana`).
2. **Product Search & Store Comparison (`/marketplace` → `/products/[id]`):** Search `"Rice"`, open a product, compare nearby store availability and prices, and click **Add to List** (or **Notify Me** on an out-of-stock store).
3. **Shopping List & Pickup Submission (`/shopping-lists`):** Open the draft list, adjust item quantity, and click **Submit to Store**. Switch to **Pickup Orders** tab to show the awaiting-confirmation banner and `Pay at Store` notice.

## Part 2: Retailer Operations (Light Operational Mode — 3 min)
4. **Operational Overview (`/dashboard`):** Sign in as `retailer1`. Show **Pending Pickup Orders**, **Low-Stock Products**, **Recent Sales**, **7-Day Revenue**, and toggle **Simple Mode** to demonstrate enlarged controls and reduced visual density.
5. **Process Pickup & Stock Reservation (`/retailer/operations?tab=pickups`):** Accept the submitted pickup order (or propose a substitution, which emits a `substitution_proposed` notification to `customer1`), mark `ready`, then `collected` — showing atomic `reserved_stock` and `current_stock` updates.
6. **Inventory & Sales (`/inventory`):** Update stock count and click Quick Sale (`1` unit) to demonstrate `FOR UPDATE` locking and `StockMovement` logging.

## Part 3: Intelligence Mode & F0–F3 Research (Dark Mode — 4 min)
7. **Demand Signals (`/signals`):** Click **Advanced Analytics → Demand Signals** to enter dark Intelligence Mode (`INTELLIGENCE MODE` badge). Show `F1`/`F2`/`F3` totals (`Views`, `Searches`, `OOS Searches`, `Notify-Me`, `Unavail. Pickup`) and 30-day trend chart.
8. **Forecasting (`/forecasts`):** Select `retailer1`'s store and a product, compare `Observed Sales` vs `7-Day Forecast` across tiers `F0`–`F3`, and point out the heuristic `±1.645σ` residual band.
9. **F2 vs F0+ Evaluation (`/research`):** Present the non-dismissible `Research Integrity Notice`, fixed-origin 4-fold rolling CV protocol, WAPE + per-series MASE + 95% moving-block bootstrap CIs, and explain honestly why `F0+`/`F2` deltas are modest on inventory-censored synthetic sales.

## Part 4: Big Data, GraphX & Admin Governance (3 min)
10. **Command Center & Graph Explorer (`/dashboard/command-center`, `/dashboard/graph-explorer`):** Show MinIO Lakehouse, Kafka + Apicurio (`6` schemas), exact Spark `local[2]` reconciliation (`392,274` rows, `1,415,601` units, `0.0` revenue drift), and interactive Cytoscape.js GraphX networks (`Store–Product`, `Product Association`, `Customer Interest`).
11. **Admin Governance (`/admin`):** Sign in as `admin1`. Show pending retailer onboarding approval, store verification/suspension (with `ConfirmDialog`), catalogue governance, and immutable `AuditLog` entries.
