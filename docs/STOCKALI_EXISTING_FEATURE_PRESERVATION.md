# STOCKALI — Existing Feature Preservation Registry

This document records all existing working components across `C:\STOCKALI` (commits `1adf117`, `29f3725`, `528e238`, `8ff9297`, `e5c2a08`, `eed832d`, `2d1b3d3`, `9fa0a0c`) that are strictly preserved and extended without removal or breaking changes.

## 1. Existing Frontend Routes (Next.js 15)
- `/` — Landing / redirect
- `/login` — JWT login page
- `/marketplace` — B2C Customer product search, availability & notify-me
- `/map` — PostGIS + Leaflet nearby store discovery map
- `/dashboard` — B2B Retailer Intelligence Dashboard
- `/dashboard/graph-explorer` — Apache Spark GraphX Cytoscape.js Explorer
- `/inventory` — Store inventory management
- `/products` — Shared product catalog
- `/signals` — Demand signals & out-of-stock / restock visibility
- `/forecasts` — Store-product demand forecasts
- `/replenishment` — Replenishment recommendations
- `/research` — Central F2 vs F0+ ML Research Lab
- `/admin` — Admin & Quality oversight

## 2. Existing Backend API Routers (`/api/v1/`)
- `/health` (`health.py`)
- `/auth` (`auth.py`: `/login`, `/register`, `/me`)
- `/stores` (`stores.py`: `/`, `/nearby`, `/geojson`, `/{store_id}`)
- `/products` (`products.py`: `/`, `/categories` — strictly read-only GET)
- `/inventory` (`inventory.py`: `/store/{store_id}`, `/{store_id}/{product_id}`, `/snapshots`)
- `/sales` (`sales.py`: `/`, `/summary`)
- `/signals` (`signals.py`: `/events`, `/restock-requests`, `/summary`)
- `/forecasts` (`forecasts.py`: `/generate`, `/store/{store_id}`, `/models/performance`, `/models/feature-importance`, `/compare`)
- `/analytics` (`analytics.py`: `/dashboard`, `/stockouts`, `/replenishment`, `/admin/overview`)
- `/observability` (`observability.py`: `/status`, `/outbox/flush`, `/medallion/run`, `/spark/reconciliation`)
- `/graphs` (`graphs.py`: `/`, `/runs`, `/{graph_type}/summary`, `/vertices`, `/edges`, `/communities`, `/vertices/{vertex_id}/neighbors`, `/subgraph`)

## 3. Existing Database Tables (PostgreSQL 16 + PostGIS, Alembic `0004`)
- `users`, `stores`, `products`, `store_products`, `sales`, `inventory_snapshots`, `customer_events`, `restock_requests`, `forecasts`, `model_experiments`, `replenishment_recommendations`, `pipeline_runs`, `data_quality_checks`, `dead_letter_events`, `data_lineage`, `outbox_events`.

## 4. Existing ML, Big Data & GraphX Pipelines
- **ML (`backend/app/ml/`):** Seasonal Naive, Croston, SBA, XGBoost, LightGBM; tiers `F0`, `F0+`, `F1`, `F2`, `F3`; rolling-origin evaluation; WAPE & MASE; M5 external benchmark (`data/raw/m5/`, `is_synthetic=False`).
- **Kafka + Apicurio:** `stockali.sales.events`, `stockali.inventory.events`, `stockali.customer.events`, `stockali.restock.events`, `stockali.pickup.events`, `stockali.events.dlq`; 6 JSON Schemas in Apicurio Registry.
- **MinIO Medallion:** `stockali-bronze`, `stockali-silver`, `stockali-gold`.
- **Spark 4.3.0 (`spark/jobs/`):** `batch_events.py`, `batch_analytics.py`, `batch_m5.py`, `batch_ml_features.py`, `streaming_events.py`.
- **GraphX Scala 2.13 (`spark/graphx/`):** `ProductAssociationGraph`, `StoreProductGraph`, `CustomerInterestGraph`.
