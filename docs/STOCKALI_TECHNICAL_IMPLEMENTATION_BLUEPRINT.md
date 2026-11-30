# STOCKALI — Technical Implementation Blueprint

**Audited Git HEAD:** `9889fb2` | **Stack:** Next.js 15, FastAPI, PostgreSQL 16 + PostGIS 3, Kafka KRaft 3.8.1, Apicurio 2.6.2, MinIO, Spark 4.3.0, Scala 2.13 GraphX, scikit-learn / XGBoost / LightGBM.

---

## 1. Current vs Target Data-Flow Architecture
```mermaid
flowchart LR
    UI["Next.js 15 (B2C / B2B / Admin / Lab)"] --> API["FastAPI v1 (15 Routers + RBAC)"]
    API -->|ACID + FOR UPDATE| PG["PostgreSQL 16 + PostGIS (34 Tables)"]
    API -->|Transactional Outbox| OB["outbox_events"]
    OB -->|Apicurio Schema Check| K["Kafka KRaft (6 Topics)"]
    K -->|Spark Streaming local[2]| MINIO["MinIO Bronze / Silver / Gold"]
    MINIO --> ML["ML F0-F3 + GraphX Scala 2.13"]
    ML -->|Persisted Outputs| PG
```
> **Invariant:** PostgreSQL is the sole transactional source of truth. Analytical pipelines (Spark/ML/GraphX) read from MinIO/PostgreSQL and write only to analytical tables (`forecasts`, `model_experiments`, `replenishment_recommendations`, `pipeline_runs`), never mutating transactional `store_products.current_stock`.

---

## 2. Database Entity Audit & Minimal Safe Migration (`0006`)
- **Existing Coverage (34 `public` tables at Alembic `0005`)**: `User`, `CustomerProfile`, `Store`, `StoreStaff`, `StoreVerification`, `Product`, `StoreProduct`, `InventoryBatch`, `StockMovement`, `InventorySnapshot`, `RestockRecord`, `CustomRestockCategory`, `PriceRecord`, `ShoppingList`, `ShoppingListItem`, `PickupRequest`, `PickupRequestItem`, `RestockRequest`, `CustomerEvent`, `Notification`, `Forecast`, `ReplenishmentRecommendation`, `DiscountRecommendation`, `StoreHighlight`, `ModelExperiment`, `AuditLog`, `SupportRequest`, `PlatformSetting`, `OutboxEvent`, `PipelineRun`, `DataQualityCheck`, `DataLineage`, `DeadLetterEvent`, `Sale`.
- **Required Minimal Migration (`0006_multitenant_and_reservations`)**:
  1. `stores.owner_user_id` (`UUID`, nullable FK -> `users.id`, indexed; backfilled to `retailer1` for backward compatibility).
  2. `store_staff.user_id` (`UUID`, nullable FK -> `users.id`, indexed) so invited staff authenticate and are checked against `permissions_json`.
  3. `store_products.reserved_stock` (`INTEGER NOT NULL DEFAULT 0`, `CHECK (reserved_stock >= 0 AND reserved_stock <= current_stock)`).
  4. `price_history` append-only table (`store_id`, `product_id`, `selling_price`, `purchase_cost`, `discount_pct`, `changed_by`, `changed_at`) for `B2B-F-05`.

---

## 3. Multi-Tenancy, RBAC & Inventory Transaction Boundaries
1. **Store Ownership & Staff Guard**:
   - Introduce `require_store_access(store_id, permission)` dependency:
     - `admin` -> allowed.
     - `retailer` -> allowed if `store.owner_user_id == current_user.id` OR `StoreStaff(store_id, user_id=current_user.id, status='active')` includes `permission`.
     - Otherwise -> `403 Forbidden`.
2. **Atomic Pickup Reservation Rules**:
   - `submit_shopping_list`: `SELECT ... FOR UPDATE` on `ShoppingList` -> `409` on duplicate submit (already implemented in `9889fb2`).
   - `update_pickup_status` (`submitted -> accepted/packing/ready`): `SELECT ... FOR UPDATE` on `StoreProduct` -> verify `current_stock - reserved_stock >= confirmed_qty`, increment `reserved_stock += confirmed_qty`.
   - `update_pickup_status` (`-> collected`): decrement both `current_stock -= confirmed_qty` and `reserved_stock -= confirmed_qty`, write `StockMovement(movement_type='sale')`.
   - `update_pickup_status` / customer cancel (`-> cancelled/expired/declined`): release `reserved_stock -= confirmed_qty`.
3. **Suspended Store Filtering**:
   - B2C `GET /api/v1/products`, `/products/compare`, `/stores/nearby` must exclude stores where `StoreVerification.status == 'suspended'`.

---

## 4. API & Event-Pipeline Completions
- **Customer Draft & Cancel**: `PATCH /api/v1/customer/shopping-lists/{id}`, `DELETE /api/v1/customer/shopping-lists/{id}/items/{item_id}`, `POST /api/v1/customer/pickups/{id}/cancel`.
- **Retailer Catalog & Pickups**: `POST /api/v1/retailer/catalog/link`, `PATCH /api/v1/retailer/catalog/{id}`, `PATCH /api/v1/retailer/listings/{id}/active`, join `current_stock` into `GET /api/v1/retailer/pickups`.
- **Event Linkage (`SHR-C-08`)**: Enqueue `pickup.collected` / `pickup.cancelled` outbox events on retailer terminal transitions so Spark & GraphX consume full pickup outcomes.
- **ML & Big Data Integrity**: Keep `F0`–`F3` strictly isolated; never blend Kaggle M5 (`is_synthetic=False`) with synthetic runs; schedule `batch_analytics.py` via cron/container entrypoint to keep PostgreSQL reconciliation current.
