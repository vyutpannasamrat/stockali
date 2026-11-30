# STOCKALI — Final Demonstration Guide

## 1. Startup & Required Compose Profiles
Start the core platform (PostgreSQL+PostGIS, FastAPI, Next.js):
```cmd
docker compose up -d --build
```
Or start the complete stack including Lakehouse (MinIO), Streaming (Kafka KRaft + Apicurio), and Spark (`local[2]`):
```cmd
docker compose --profile lakehouse --profile streaming --profile spark up -d --build
```
Verify running containers within the Docker memory budget:
```cmd
docker ps --format "table {{.Names}}\t{{.Status}}"
docker stats --no-stream
```
Complete-stack containers: `stockali_db`, `stockali_backend`, `stockali_frontend`, `stockali_minio`, `stockali_kafka`, `stockali_apicurio`, `stockali_spark`.

## 2. Database Migration & Seed Setup
If starting on a fresh database:
```cmd
docker compose exec -T backend alembic upgrade head
docker compose exec -T backend python -m app.data.generator
docker compose exec -T backend python -m app.seed_v3
docker compose exec -T backend python -m app.ml.pipeline
```
Seeded demo roles (use the demo passwords configured in your local `.env` / seed script; never commit `.env` or real credentials):
- **Customer**: `customer1` (role: `customer`)
- **Retailer**: `retailer1` (role: `retailer`)
- **Admin**: `admin1` (role: `admin`)

## 3. End-to-End Demonstration Sequence
1. **Customer Workflow (B2C)**:
   - Open `http://localhost:3000/login` and sign in as `customer1`.
   - Open `/marketplace`: search by product name, brand, barcode, or typo-tolerant query (e.g., `Sourdogh`), use autocomplete, filter by category/radius, and compare prices across nearby stores.
   - Open `/map`: inspect nearby stores and freshness indicators.
   - Open `/stores/<store_id>`: inspect store verification badge, policies, highlights, and catalog.
   - Open `/shopping-lists`: create a store-specific shopping list, add items/notes, submit (`pay_at_store` enforced — no in-app payment), and track pickup status.
   - Open `/account`: manage profile preferences, notification centre, and `[DEMONSTRATION]` contact OTP verification (`123456`).
2. **Retailer Workflow (B2B)**:
   - Sign in as `retailer1`.
   - Open `/dashboard` and `/retailer/operations`: inspect KPIs, manage verification docs & staff, record stock movements (`received`, `sale`, `damaged`, `reserved`), inspect FEFO inventory batches & expiry alerts, manage pricing/margins, review restock & smart discount recommendations, and transition submitted customer pickup orders (`accepted` -> `packing` -> `ready` -> `collected`).
3. **Admin Workflow**:
   - Sign in as `admin1` and open `/admin`: review store verification requests, suspend/reinstate stores, inspect stale inventory & duplicate listings, resolve support requests, and verify immutable `audit_logs`.
4. **Intelligence & Research Workflow**:
   - Open `/forecasts` and `/research`: compare `F0`, `F0+`, `F1`, `F2`, and `F3` WAPE/MASE metrics (explicitly separated between `[SYNTHETIC]` operational experiments and real-world Kaggle M5 `F0` benchmarks).
   - Open `/dashboard/command-center`: inspect ABC-XYZ segmentation, stockout risk, and replenishment recommendations.
5. **Data Engineering & GraphX Workflow**:
   - Open `/dashboard/command-center` (Data Engineering & Observability panel): inspect Kafka + Apicurio schema registry status, DLQ count, MinIO Bronze/Silver/Gold counts, and Spark 4.3.0 PostgreSQL reconciliation.
   - Open `/dashboard/graph-explorer`: inspect the 3 Scala 2.13 Spark GraphX networks (`product-association`, `store-product`, `customer-interest`) and click vertices to inspect 64-bit `vertex_id`, degree, PageRank, and community attributes.

## 4. Known Demonstration-Only Limitations
- **Contact Verification (`1.A.2`)**: Uses `[DEMONSTRATION]` OTP `123456`; no external SMS/SMTP gateway is connected.
- **Push/SMS Alerts (`1.L.7-8`)**: In-app notifications are persisted in PostgreSQL; external push/SMS gateways are not wired.
- **Multi-Tenant Store Ownership (`2.A`)**: Enforced server-side via `Store.owner_id`, `StoreStaff`, `get_accessible_store_ids()`, and `require_store_access()`; new retailer registrations enter `retailer_status="pending"` until approved by an Administrator.
- **Product Association Graph (`V3-P3`)**: Built from multi-product `session_id` co-occurrence in `customer_events` (not POS transaction baskets, as `sales` has no `transaction_id`).
- **Spark Execution Mode (`V3-P2`)**: Runs on single-node `local[2]` inside `stockali_spark`, not a multi-node YARN/K8s cluster.
- **Mobile App (`6.3`)**: Responsive Next.js 15 web UI; no Flutter mobile codebase exists.
