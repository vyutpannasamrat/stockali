# STOCKALI — Complete Feature Traceability Matrix

Status Legend:
- `IMPLEMENTED`: Real end-to-end functionality backed by PostgreSQL/API/Spark/GraphX/UI.
- `PARTIAL`: Partially implemented (currently being extended in this completion pass).
- `DEMONSTRATION`: Clearly labelled demonstration workflow where external providers (SMS/email/push/POS) are unavailable.
- `EXTERNAL`: Requires external third-party integration not present locally.

## 1. B2C Features — Customer Portal

### A. Customer account and profile
| # | Original Feature | Status | Route / Page | Backend / DB Evidence |
|---|---|---|---|---|
| 1.A.1 | Sign up and log in | IMPLEMENTED | `/login` | `POST /api/v1/auth/register`, `POST /api/v1/auth/login`, `users` |
| 1.A.2 | Phone number or email verification | PARTIAL → DEMONSTRATION | `/account` | `POST /api/v1/customer/verify-contact`, `customer_profiles` (demo OTP) |
| 1.A.3 | Select preferred language | PARTIAL → IMPLEMENTED | `/account` | `PUT /api/v1/customer/profile`, `customer_profiles.preferred_language` |
| 1.A.4 | Set location manually or with permission | PARTIAL → IMPLEMENTED | `/map`, `/account` | `PUT /api/v1/customer/profile`, `GET /api/v1/stores/nearby` |
| 1.A.5 | Set preferred search radius | PARTIAL → IMPLEMENTED | `/map`, `/marketplace`, `/account` | `customer_profiles.search_radius_km` |
| 1.A.6 | Save home, work, or other locations | PARTIAL → IMPLEMENTED | `/account` | `customer_profiles.saved_locations` |
| 1.A.7 | Manage personal profile and notification preferences | PARTIAL → IMPLEMENTED | `/account` | `customer_profiles.notification_prefs` |
| 1.A.8 | View saved products and shopping lists | PARTIAL → IMPLEMENTED | `/account`, `/shopping-lists` | `customer_profiles.saved_product_ids`, `shopping_lists` |
| 1.A.9 | View past pickup requests | PARTIAL → IMPLEMENTED | `/shopping-lists` | `GET /api/v1/customer/pickups`, `pickup_requests` |
| 1.A.10 | Manage privacy and account settings | PARTIAL → IMPLEMENTED | `/account` | `customer_profiles.privacy_settings` |

### B. Product search and discovery
| # | Original Feature | Status | Route / Page | Backend / DB Evidence |
|---|---|---|---|---|
| 1.B.1 | Search products by name | IMPLEMENTED | `/marketplace` | `GET /api/v1/products?q=...` |
| 1.B.2 | Search by brand, category, model, or barcode | PARTIAL → IMPLEMENTED | `/marketplace` | `GET /api/v1/products?q=...` (`brand`, `model_name`, `barcode`, `sku`, `category`) |
| 1.B.3 | Autocomplete suggestions | PARTIAL → IMPLEMENTED | `/marketplace` | `GET /api/v1/products/autocomplete` |
| 1.B.4 | Typo-tolerant search | PARTIAL → IMPLEMENTED | `/marketplace` | Fuzzy trigram/SequenceMatcher fallback in `GET /api/v1/products` |
| 1.B.5 | Search using alternate product names | PARTIAL → IMPLEMENTED | `/marketplace` | `products.alternate_names` |
| 1.B.6 | Browse categories (Groceries/kirana, Dairy, Bakery, Pharmacy, Electronics, Electrical, Other) | PARTIAL → IMPLEMENTED | `/marketplace` | `GET /api/v1/products/categories` + category chips |
| 1.B.7 | View recently searched products | PARTIAL → IMPLEMENTED | `/marketplace` | Client + `GET /api/v1/products/popular-searches` |
| 1.B.8 | View popular searches | PARTIAL → IMPLEMENTED | `/marketplace` | `GET /api/v1/products/popular-searches` |
| 1.B.9 | View locally trending products | PARTIAL → IMPLEMENTED | `/marketplace` | `GET /api/v1/customer/trends` |
| 1.B.10 | Filter by price, distance, availability, verified-store status | PARTIAL → IMPLEMENTED | `/marketplace`, `/map` | `GET /api/v1/products/compare` |
| 1.B.11 | Sort by nearest store, lowest price, in-stock availability, customer-selected criteria | PARTIAL → IMPLEMENTED | `/marketplace` | `sort_by` in `GET /api/v1/products/compare` |

### C. Nearby store discovery & D. Product availability & E. Price comparison & F. Store profile
| # | Original Feature | Status | Route / Page | Backend / DB Evidence |
|---|---|---|---|---|
| 1.C.1–10 | Nearby store discovery, map, list, distance, address, hours, category, contact, pickup support, verification, last update, public profile | IMPLEMENTED / EXTENDED | `/map`, `/stores/[id]` | `GET /api/v1/stores/nearby`, `GET /api/v1/stores/{id}/profile`, PostGIS `ST_Distance` |
| 1.D.1–8 | Stock visibility (in/low/out/unconfirmed, reported qty, last update, stale warning, pickup-confirmed distinction) | IMPLEMENTED / EXTENDED | `/marketplace`, `/stores/[id]` | `store_products`, `is_stale` freshness flag |
| 1.E.1–12 | Shop-to-shop price comparison (pack size, weight, volume, qty, unit price, distance, stock, verification, discounts, max price, max distance, lowest-price badge) | PARTIAL → IMPLEMENTED | `/marketplace` | `GET /api/v1/products/compare`, `price_records` |
| 1.F.1–11 | Store profile & catalog (name, location, category, verified badge & explanation, hours, listings, highlights, featured, pickup info, policies, moderated feedback) | PARTIAL → IMPLEMENTED | `/stores/[id]` | `GET /api/v1/stores/{id}/profile`, `store_highlights`, `store_verifications` |

### G. Shopping lists, H. Pickup & collection, I. OOS notifications, J. Trends, K. Highlights, L. Notifications
| # | Original Feature | Status | Route / Page | Backend / DB Evidence |
|---|---|---|---|---|
| 1.G.1–16 | Store-specific shopping lists, quantities, notes, substitutions, submit, store response, accept/reject substitutions, cancel, estimated total | PARTIAL → IMPLEMENTED | `/shopping-lists`, `/stores/[id]` | `shopping_lists`, `shopping_list_items`, `/api/v1/customer/shopping-lists` |
| 1.H.1–11 | Full pickup lifecycle (`submitted` → `accepted`/`declined` → `packing` → `ready` → `collected` / `cancelled` / `expired`), pay at store, no in-app payments | PARTIAL → IMPLEMENTED | `/shopping-lists` | `pickup_requests`, `pickup_request_items`, Kafka `stockali.pickup.events` |
| 1.I.1–9 | Notify-me subscriptions, store-specific alerts, active list, cancel, acknowledgment, confirmed restock, nearby alternative, estimated vs confirmed | IMPLEMENTED / EXTENDED | `/marketplace`, `/account` | `restock_requests`, `POST /api/v1/signals/restock-requests`, `DELETE` |
| 1.J.1–9 | Local trends by area, rising interest, popular categories, requested unavailable, newly listed, store specialties, uncommon availability | PARTIAL → IMPLEMENTED | `/marketplace` | `GET /api/v1/customer/trends` |
| 1.K.1–8 | Store highlights, uncommon/low-price/popular/rising/new arrivals, highlight reasons, sponsored vs data-driven label | PARTIAL → IMPLEMENTED | `/stores/[id]`, `/marketplace` | `store_highlights`, `GET /api/v1/customer/highlights` |
| 1.L.1–11 | Customer in-app notification centre + preferences + push/SMS demo placeholder | PARTIAL → IMPLEMENTED / DEMONSTRATION | `/account` | `notifications`, `GET /api/v1/customer/notifications` |

## 2. B2B Features — Retailer Portal
| Section | Original Features | Status | Route / Page | Backend / DB Evidence |
|---|---|---|---|---|
| 2.A | Retailer registration, multi-store, verification docs, status, staff & roles, history, badge, notices | PARTIAL → IMPLEMENTED | `/retailer/operations` | `store_verifications`, `store_staff`, `/api/v1/retailer/verification`, `/staff` |
| 2.B | Retailer dashboard (KPIs, inventory value, low/OOS/slow/near-expiry, signals, pickups, recommendations) | IMPLEMENTED / EXTENDED | `/dashboard`, `/dashboard/command-center` | `GET /api/v1/analytics/dashboard` |
| 2.C | Product catalog management (shared search, standardized/store-specific, SKU/barcode/size/weight/vol/image, duplicate detection, bulk edit, CSV/Excel import/export, DQ warnings) | PARTIAL → IMPLEMENTED | `/products`, `/retailer/operations` | `/api/v1/retailer/catalog/*` (CSV import/export, duplicate check, bulk update) |
| 2.D | Inventory management (received, sales, damaged, missing, expired, returns, adjustments, reasons, movement history, min/max/safety, reserved pickup, sellable vs unsellable, temp unavailable, reconfirm) | PARTIAL → IMPLEMENTED | `/inventory`, `/retailer/operations` | `stock_movements`, `/api/v1/retailer/inventory/movements`, `/reconfirm` |
| 2.E | Batch & expiry (batch ID, qty, received/expiry/best-before, movements, near-expiry, expired separation, FEFO, clearance, category rules) | PARTIAL → IMPLEMENTED | `/retailer/operations` | `inventory_batches`, `/api/v1/retailer/batches` |
| 2.F | Price management (selling price, purchase cost, individual/bulk update, price history, min margin, discounts, warnings, publish control) | PARTIAL → IMPLEMENTED | `/retailer/operations` | `price_records`, `/api/v1/retailer/prices` |
| 2.G–H | Customer demand intelligence & demand-driven restock alerts (aggregate demand, unmet demand, priority, review/decide/track) | IMPLEMENTED / EXTENDED | `/signals`, `/replenishment` | `/api/v1/signals/*`, `/api/v1/retailer/recommendations/*` |
| 2.I–K | Restock recommendation engine, custom configurable restock categories (Dairy, Frequent, Special, Electrical, Electronics), restock trend visualization | PARTIAL → IMPLEMENTED | `/replenishment`, `/retailer/operations` | `custom_restock_categories`, `restock_records`, `/api/v1/retailer/restock-categories` |
| 2.L | Smart discount recommendations (slow-moving, aging, near-expiry, scenarios, margin check, never expired, accept/adjust/reject, outcome tracking) | PARTIAL → IMPLEMENTED | `/dashboard/command-center`, `/retailer/operations` | `discount_recommendations`, `/api/v1/retailer/discounts` |
| 2.M | Store highlight recommendations (approve/reject/pin/remove, comparison coverage) | PARTIAL → IMPLEMENTED | `/retailer/operations` | `store_highlights`, `/api/v1/retailer/highlights` |
| 2.N | Pickup list & order management (confirm/reject items, propose substitutions, pack/ready/collected/cancel/expire, prep time, policies) | PARTIAL → IMPLEMENTED | `/retailer/operations` | `pickup_requests`, `/api/v1/retailer/pickups/*` |
| 2.O–P | Retailer performance analytics & retailer notifications | PARTIAL → IMPLEMENTED | `/dashboard/command-center`, `/retailer/operations` | `/api/v1/retailer/analytics`, `/api/v1/retailer/notifications` |

## 3. Shared, 4. Admin, 5. Data Science / ML / Big Data / GraphX
| Section | Original Features | Status | Route / Page | Backend / DB Evidence |
|---|---|---|---|---|
| 3.A–E | Shared catalog, PostGIS location/distance, Kafka/Outbox/Apicurio demand events, shared notifications, trust & transparency | IMPLEMENTED | `/marketplace`, `/map`, `/stores/[id]` | `outbox_events`, Kafka 6 topics, Apicurio, `audit_logs` |
| 4 | Admin portal (verification review, suspend/reinstate, categories, catalog standards, duplicates, moderation, stale inventory, suspicious activity, support, settings, audit logs) | PARTIAL → IMPLEMENTED | `/admin` | `GET/POST /api/v1/admin/*`, `audit_logs`, `support_requests`, `platform_settings` |
| 5.A | Data Science (EDA, seasonality, ABC-XYZ segmentation, turnover, lost demand, store benchmarking, aging, affinity, concentration, geospatial, anomalies) | PARTIAL → IMPLEMENTED | `/dashboard/command-center`, `/research` | `GET /api/v1/ds/*` |
| 5.B | Machine Learning (Seasonal Naive, Croston, SBA, XGBoost, LightGBM, F0–F3, stockout risk, restock timing/qty, slow-moving, discount, anomalies) | IMPLEMENTED | `/forecasts`, `/research`, `/replenishment` | `backend/app/ml/*`, `/api/v1/forecasts/*` |
| 5.C | Big Data Engineering (Kafka KRaft, Apicurio, MinIO Bronze/Silver/Gold, Spark 4.3.0 batch + streaming, M5, ML features, GraphX Scala 2.13, observability) | IMPLEMENTED | `/dashboard/command-center`, `/dashboard/graph-explorer`, `/admin` | `spark/jobs/*`, `spark/graphx/*`, `/api/v1/observability/*`, `/api/v1/graphs/*` |
