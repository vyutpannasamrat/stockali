# PHASE 0 — Architecture Audit

## 1. Verified Stack & Runtime Topology
- **Frontend**: Next.js 15 + React + TypeScript + Tailwind CSS + Recharts + react-leaflet + Cytoscape.js (`19` pages under `frontend/src/app/`).
- **Backend**: Python 3.12 + FastAPI + SQLAlchemy 2 async (`15` v1 routers under `backend/app/api/v1/`).
- **Database**: PostgreSQL 16 + PostGIS 3 (`35` `public` application tables + `alembic_version` + `spatial_ref_sys`).
- **Event & Lakehouse**: Kafka KRaft `3.8.1`, Apicurio Registry `2.6.2.Final` (`6` schemas), MinIO (`stockali-bronze`, `stockali-silver`, `stockali-gold`).
- **Processing & Graph**: Apache Spark `4.3.0` (`local[2]` single-node mode) + Scala `2.13.18` GraphX (`3` networks).
- **ML**: `scikit-learn`, `XGBoost`, `LightGBM` (`18` persisted experiments in `model_experiments`).

## 2. Event & Data-Flow Audit
- **Observed Path**: `PostgreSQL -> outbox_events -> Apicurio Schema Check -> Kafka -> Spark Streaming (10m watermark, event_id dedup) -> MinIO Bronze/Silver/Gold -> API -> UI`.
- **Broken Link Found**: `retailer.py` `update_pickup_status` emits `pickup.<status>` (`pickup.packing`, `pickup.cancelled`), rejected by `pickup-request-v1` schema enum `['pickup.unavailable', 'pickup.requested']`.
- **Analytical Mode Honesty**: Spark runs in `local[2]` single-node mode; `product-association` GraphX uses `session_id` co-occurrence (not POS transaction baskets).

## 3. ML Research Audit
- Rolling-origin CV (`4` folds, `seed=42`) with strict `F0`–`F3` tier isolation and Kaggle M5 `F0` (`is_synthetic=False`).
- Stored metrics show `F0+` (`38.85%` XGBoost / `39.13%` LightGBM WAPE) improves over `F0` (`41.28%`/`41.27%`), while `F2`/`F3` (`39.00%`–`39.22%`) do not outperform `F0+` on the current synthetic seed.
