# STOCKALI — Product Completion Audit (15 Commercial Domains)

**Date:** 2026-12-09  
**Platform:** Next.js 15.5.29 (`:3000`) → Django 5.1.4 + DRF 3.15.2 (`:8000`) → PostgreSQL 16.9 + PostGIS 3.5.2

## Domain-by-Domain Evaluation
1. **Customer Experience:**
   - *Implemented:* Registration, login, profile/language (`EN`/`TE`/`HI`/`PA`), saved locations, search radius, shopping lists, pay-at-store pickup requests, restock requests, listing reports, PII anonymization.
   - *Incomplete / Mock:* Contact verification (`/api/v1/customer/verify-contact`) uses demo OTP `123456` (no live SMS/SMTP gateway); recently searched products use browser `localStorage` instead of server sync.
   - *Fix Applied:* Added `ErrorBanner` error handling to `/stores/[id]` (`stores/[id]/page.tsx`) so invalid store IDs no longer hang on `Loading...`.
2. **Retailer Experience:**
   - *Implemented:* Onboarding + verification document upload (private MinIO), multi-store creation & ownership, staff permissions, inventory, batches (FEFO), movements, CSV/XLSX import & CSV export, pickup queue & reminders, Corbel sales analytics studio (`/dashboard/sales-analytics`).
   - *Incomplete:* Batch-level clearance progress and multi-scenario price forecasting UI on `/retailer/operations` are partial (`P2`/`P3`).
3. **Supplier Experience (`SUP-01`):**
   - *Implemented:* Retailer-managed restock categories (`supplier_name`, `supplier_lead_time_days`, `moq`) and restock records.
   - *Missing:* Dedicated authenticated external Supplier order portal (`Accept`/`Reject`/`Dispatch`/`Delivery History`, `P2`).
4. **Marketplace Experience:**
   - *Implemented:* Product catalog (`1,122` SKUs), `ProductCard` grid/list view, INR (`en-IN`) formatting, store-scoped stock badges, side-by-side comparison (`/products/compare`). Fake ratings/courier promises intentionally excluded per STOCKALI local-pickup model.
5. **Order Management (Pickup & Fulfilment):**
   - *Implemented:* Shopping list → pay-at-store pickup reservation with PostgreSQL `SELECT ... FOR UPDATE` stock locking, substitution proposals/responses, customer cancellation, retailer status progression (`submitted` → `accepted` → `packing` → `ready` → `collected`), Celery auto-expiry (`expire_stale_pickups_task`).
6. **Inventory Intelligence:**
   - *Implemented:* Low-stock alerts, safety stock & reorder points, ABC-XYZ classification, inventory health & turnover, anomaly detection, stale-inventory governance.
7. **Demand Forecasting:**
   - *Implemented:* `F0`–`F3` signal-tier isolated models (Croston, SBA, Seasonal Naive, XGBoost, LightGBM), fixed-origin rolling CV (`seed=42`, `4` folds), `72` `ModelExperiment` records, `>=5,000` `Forecast` rows, `[SYNTHETIC]` labeling.
   - *Incomplete:* Automated periodic retraining trigger from `/research` UI (`P3`).
8. **Pricing Intelligence:**
   - *Implemented:* Store-product `PriceRecord`, `PriceHistory` audit trail, bulk price updates, discount recommendations & accept/reject/publish decisions, `/ds/discount-outcomes`.
9. **Analytics & Reporting:**
   - *Implemented:* Retailer dashboard, stockout analytics, replenishment recommendations, Corbel sales analytics (`/dashboard/sales-analytics`), admin overview.
10. **Administration & Governance:**
    - *Implemented:* Next.js `/admin` + `/admin/workspace` (Fernly Kanban) + Django Admin (`/django-admin/`), retailer approval/rejection, store verification/suspension, support ticket resolution, duplicate detection/merge, category merge, retention purge, immutable `AuditLog`.
11. **Notifications:**
    - *Implemented:* In-app customer & retailer notifications, mark read / read-all, scheduled low-stock check (`generate_scheduled_notifications_task`), pickup expiry alerts, pickup reminder dispatch.
    - *Missing:* Live push/SMS/email gateway (`P3`).
12. **Search & Discovery:**
    - *Implemented:* Name/brand/category/barcode/alternate-name search, autocomplete, popular searches, locally trending products, price/distance/availability/verified-store sorting.
13. **Geospatial Intelligence:**
    - *Implemented:* PostGIS `geography(Point, 4326)` on `stores.location` & `india_localities.centroid`, `2–25 km` radius discovery, GeoJSON endpoint, `react-leaflet` interactive map, 6 Indian city presets (including Pune).
14. **Data Engineering:**
    - *Implemented:* Transactional `OutboxEvent` (`704` published), `6` Kafka topics, Apicurio Registry, MinIO Medallion (`bronze` `142`, `silver` `9`, `gold` `175`), PySpark batch/streaming, Scala GraphX (`local[2]`), `53` passing `DataQualityCheck`s, `222` `DataLineage` records.
15. **ML Functionality:**
    - *Implemented:* Feature engineering, WAPE/MASE evaluation, store-level & product-level forecast serving, GraphX customer-interest/store-product/product-association graphs.
    - *Disclosure:* All ML & demand data is synthetic (`[SYNTHETIC]`).
