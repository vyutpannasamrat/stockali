# STOCKALI — API Reference (`/api/v1`)

## Authentication & Health
- `GET /api/v1/health` — Database + PostGIS status
- `POST /api/v1/auth/register`, `POST /api/v1/auth/login`, `GET /api/v1/auth/me`

## B2C Discovery, Store Profiles, Shopping Lists & Pickups
- `GET /api/v1/products` — Read-only search across name, brand, model, barcode, SKU, category, alternate names + typo-tolerant fallback
- `GET /api/v1/products/categories`, `/autocomplete`, `/popular-searches`
- `GET /api/v1/products/compare` — Shop-to-shop price, discount, pack size, freshness & PostGIS distance comparison
- `GET /api/v1/stores`, `/nearby`, `/geojson`, `/{store_id}`
- `GET /api/v1/customer/stores/{store_id}/profile` — Public store profile, verification badge, highlights & catalog
- `GET /api/v1/customer/trends`, `/highlights`
- `GET/PUT /api/v1/customer/profile`, `POST /api/v1/customer/verify-contact` (`[DEMONSTRATION]` OTP `123456`)
- `GET/POST /api/v1/customer/shopping-lists`, `POST /api/v1/customer/shopping-lists/{id}/submit`
- `GET /api/v1/customer/pickups`, `POST /api/v1/customer/pickups/{id}/substitution-response`, `/cancel`
- `GET /api/v1/customer/notifications`, `POST /api/v1/customer/notifications/{id}/read`
- `POST /api/v1/signals/events`, `POST/GET /api/v1/signals/restock-requests`, `DELETE /api/v1/customer/restock-requests/{id}`

## B2B Retailer Operations (`retailer`, `admin`)
- `GET /api/v1/analytics/dashboard`, `/stockouts`, `/replenishment`, `/admin/overview`
- `GET/PUT /api/v1/inventory/*`, `POST /api/v1/retailer/inventory/{store_id}/{product_id}/reconfirm`
- `GET/POST /api/v1/retailer/verification`, `/verification/documents`, `/staff`
- `GET/POST /api/v1/retailer/batches`, `/movements`, `/restock-categories`, `/restock-records`
- `GET/PUT /api/v1/retailer/prices*`, `GET/POST /api/v1/retailer/discounts*`, `/highlights*`
- `GET/POST /api/v1/retailer/pickups*` (full lifecycle: `accepted`, `declined`, `packing`, `ready`, `collected`, `cancelled`, `expired`)
- `GET /api/v1/retailer/catalog/export-csv`, `POST /api/v1/retailer/catalog/import-csv`, `GET /api/v1/retailer/performance`, `/notifications`

## Data Science, ML, GraphX, Observability & Admin
- `POST /api/v1/forecasts/generate`, `GET /api/v1/forecasts/store/{id}`, `/models/performance`, `/models/feature-importance`, `/compare`
- `GET /api/v1/ds/abc-xyz`, `/inventory-health`, `/anomalies`
- `GET /api/v1/graphs`, `/runs`, `/{graph_type}/summary`, `/vertices`, `/edges`, `/communities`, `/vertices/{id}/neighbors`, `/subgraph`
- `GET /api/v1/observability/status`, `/spark/reconciliation`, `POST /api/v1/observability/outbox/flush`, `/medallion/run`
- `GET/POST/PUT /api/v1/admin/{verifications*,stale-inventory,duplicates,support-requests*,settings*,audit-logs}`
