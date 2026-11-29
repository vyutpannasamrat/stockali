# STOCKALI — End-to-End Demonstration Guide

## Demo Accounts (Local Development Only)
- Customer: `customer1` (role: `customer`)
- Retailer: `retailer1` (role: `retailer`)
- Administrator: `admin1` (role: `admin`)
*(Sign in via `http://localhost:3000/login`)*

## 7 End-to-End Journeys
1. **Journey A — Customer Discovery & Pickup:**
   - Sign in as `customer1` → `/account` (set radius, language, demo OTP `123456`, view notifications) → `/marketplace` (search by name/brand/typo-tolerant query, compare store prices) → `/map` (PostGIS + Leaflet nearby stores) → `/stores/<id>` (public store profile & highlights) → `/shopping-lists` (create & submit store list, track pickup, pay at store).
2. **Journey B — Out-of-Stock Demand Loop:**
   - On `/marketplace`, search/filter an out-of-stock item, click **Notify Me** (`POST /api/v1/signals/restock-requests` + `oos_search` event) → sign in as `retailer1` → `/signals` & `/replenishment` → update stock in `/inventory` or `/retailer/operations`.
3. **Journey C — Retailer Operations:**
   - Sign in as `retailer1` → `/dashboard` → `/retailer/operations` (approve/pack/ready/collect pickups, inspect FEFO batches & expiry, stock movements audit, smart discount approval, restock categories, verification & staff) → `/products` & `/inventory`.
4. **Journey D — Administrator Governance:**
   - Sign in as `admin1` → `/admin` (review store verifications, stale inventory, duplicate listings, support requests, platform settings, audit logs).
5. **Journey E — ML & Central Research (`F2` vs `F0+`):**
   - `/research` & `/forecasts` & `/dashboard/command-center` (compare `F0`, `F0+`, `F1`, `F2`, `F3` WAPE/MASE metrics, Seasonal Naive/Croston/SBA/XGBoost/LightGBM, ABC-XYZ segmentation, lost demand, anomalies).
6. **Journey F — Big Data Pipeline:**
   - Trigger business events → `/dashboard/command-center` (observability cards) → run `batch_events.py`, `batch_analytics.py`, `streaming_events.py --available-now` → verify `GET /api/v1/observability/spark/reconciliation`.
7. **Journey G — GraphX Intelligence:**
   - Open `/dashboard/graph-explorer` → explore `Store–Product Network`, `Product Association`, and `Customer Interest (Pseudonymous)` → click any node to inspect GraphX attributes & expand 1-hop neighbors.
