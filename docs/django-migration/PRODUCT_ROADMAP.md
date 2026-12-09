# STOCKALI — Prioritized Product Roadmap

Aligned strictly with STOCKALI's core model (**Demand-Aware Local Commerce & Retail Intelligence**).

## P0 / P1 (Satisfied in Current Release)
- Complete Customer local discovery (`2–25 km` PostGIS), price/stock comparison, shopping lists, pay-at-store pickup reservations (`SELECT ... FOR UPDATE`), and `/stores/[id]` error handling.
- Complete Retailer operations (onboarding, verification upload, multi-store inventory, FEFO batches, CSV/XLSX imports, pricing, Corbel sales analytics, pickup fulfilment, auto-expiry).
- Complete ML & Big Data intelligence (`F0`–`F3` forecasts, replenishment, GraphX communities, Kafka/MinIO/Spark observability).
- Complete Admin governance (Next.js `/admin`, `/admin/workspace`, Django `/django-admin/`).

## P2 (Near-Term Commercial Enhancements)
1. **External Supplier Portal (`SUP-01`):** Dedicated authenticated `supplier` role view for viewing retailer restock orders, confirming dispatch, and tracking lead-time SLAs.
2. **Real SMS/Email OTP Gateway (`B2C-A-02`):** Replace demo OTP `123456` with configurable SMTP/SMS provider when production credentials are supplied.
3. **Cross-Device Recently Searched & Saved Sync (`B2C-B-13`):** Persist recent searches in `CustomerProfile` alongside `localStorage`.
4. **Price-Elasticity What-If Simulator (`B2B-L-05`):** Interactive candidate price scenario preview on `/retailer/operations`.

## P3 (Long-Term Extensions)
1. **Multi-Node Spark Cluster Deployment:** Scale `stockali_spark` from `local[2]` to a multi-worker Spark cluster when dataset volume outgrows single-node memory.
2. **Automated Scheduled Model Retraining UI (`BD-C-09`):** Trigger Celery + Spark retraining pipelines directly from `/research` with MLflow tracking.
3. **Web Push / WhatsApp Pickup Alerts (`SHR-D-07`):** Optional external notification channels.
