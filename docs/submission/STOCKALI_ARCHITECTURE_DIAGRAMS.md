# STOCKALI — Architecture & Technical Diagrams

All diagrams below reflect the actual implemented codebase in `C:/Projects/stockali`.

## 1. System Architecture
```mermaid
flowchart LR
  UI["Next.js 15 Frontend<br/>Operational (Light) + Intelligence (Dark)"] --> API["FastAPI Backend (/api/v1)"]
  API --> PG["PostgreSQL 16 + PostGIS 3.5"]
  API --> OUT["outbox_events (ACID)"]
  OUT --> KAF["Apache Kafka 3.8.1 (KRaft)"]
  KAF --> API_REG["Apicurio Registry 2.6.2"]
  KAF --> MINIO["MinIO S3A<br/>Bronze / Silver / Gold"]
  PG --> SPARK["Apache Spark 4.3.0 (local[2])<br/>Batch + Structured Streaming"]
  PG --> GRAPHX["Scala 2.13 GraphX<br/>3 Networks"]
  SPARK --> MINIO
  GRAPHX --> MINIO
  PG --> ML["ML Pipeline (F0-F3)<br/>Croston, SBA, XGBoost, LightGBM"]
```

## 2. Customer, Retailer & Admin Workflows
```mermaid
flowchart TD
  C["Customer"] --> C1["Nearby Stores (2-25 km)"]
  C --> C2["Search & Compare Stores"]
  C --> C3["Shopping List -> Submit Pickup"]
  C --> C4["Track Status / Cancel / Notify-Me"]
  R["Retailer"] --> R1["Overview & Pending Pickups"]
  R --> R2["Confirm Qty / Propose Sub / Mark Ready"]
  R --> R3["Inventory, Sales & Restocking"]
  R --> R4["Intelligence Mode (Forecasts, Signals, GraphX)"]
  A["Admin"] --> A1["Approve Pending Retailers"]
  A --> A2["Verify/Suspend Stores & Merge Categories"]
  A --> A3["Inspect Immutable Audit Logs"]
```

## 3. Database ER Model (Core Tables)
```mermaid
erDiagram
  USERS ||--o{ STORES : owns
  INDIA_LOCALITIES ||--o{ STORES : locates
  STORES ||--o{ STORE_PRODUCTS : lists
  PRODUCTS ||--o{ STORE_PRODUCTS : listed_in
  STORES ||--o{ SALES : records
  PRODUCTS ||--o{ SALES : sold_in
  USERS ||--o{ SHOPPING_LISTS : creates
  SHOPPING_LISTS ||--o{ PICKUP_REQUESTS : submits
  STORES ||--o{ PICKUP_REQUESTS : fulfills
  STORES ||--o{ CUSTOMER_EVENTS : observes
  STORES ||--o{ FORECASTS : predicts
```

## 4. Authentication & Authorization
```mermaid
sequenceDiagram
  participant U as User
  participant A as /api/v1/auth
  participant DB as PostgreSQL
  participant G as Protected Route
  U->>A: POST /auth/register (role=retailer)
  A->>DB: Save role="customer", retailer_status="pending"
  U->>A: POST /auth/login
  A->>DB: Verify bcrypt(SHA256(pw))
  A-->>U: JWT (sub, role, iss, aud, exp)
  U->>G: Request + Bearer JWT
  G->>G: require_roles() + require_store_access()
  G-->>U: 200 OK or 401/403
```

## 5. Event Ingestion & 6. Kafka to Bronze/Silver/Gold
```mermaid
flowchart LR
  TX["Business TX (Sale/Pickup/Inventory/Signal)"] --> OB["outbox_events"]
  OB -->|flush_outbox| K["Kafka 5 Domain Topics"]
  K -->|Apicurio Valid| BR["MinIO Bronze Parquet"]
  K -->|Invalid Schema| DLQ["dead_letter_events"]
  BR -->|Deduplicate event_id + Bot Filter| SI["MinIO Silver Parquet"]
  SI --> GO["MinIO Gold Aggregates & ML Features"]
```

## 7. Spark & GraphX Processing
```mermaid
flowchart TD
  PG["PostgreSQL (sales, inventory, products, stores, customer_events)"] --> JDBC["Spark JDBC Streaming"]
  JDBC --> BA["batch_analytics.py -> Gold Sales & Inventory"]
  JDBC --> BF["batch_ml_features.py -> Gold F0-F3 Features"]
  JDBC --> GX["Scala 2.13 GraphX (EdgePartition2D, MEMORY_AND_DISK)"]
  GX --> PA["ProductAssociationGraph (1122V, 6722E)"]
  GX --> SP["StoreProductGraph (1691V, 25319E)"]
  GX --> CI["CustomerInterestGraph (277398V, 499411E)"]
```

## 8. F0–F3 Forecasting & Evaluation
```mermaid
flowchart LR
  P["Panel Data (<= last_date)"] --> F0["F0: Sales + Calendar"]
  F0 --> F0P["F0+: + Stock & Stockouts"]
  F0P --> F1["F1: + Views & Searches"]
  F1 --> F2["F2: + OOS Searches & Notify-Me"]
  F2 --> F3["F3: + Unavailable Pickups"]
  F3 --> CV["Fixed-Origin 4-Fold CV (7d) -> WAPE, Per-Series MASE, Block Bootstrap CI"]
```

## 9. Inventory Reservation & Pickup Lifecycle
```mermaid
stateDiagram-v2
  [*] --> submitted: Customer submits list
  submitted --> accepted: Retailer reserves stock (FOR UPDATE)
  submitted --> declined: Retailer declines
  accepted --> packing: Retailer packs order
  packing --> ready: Ready for store pickup
  ready --> collected: Deduct current_stock & reserved_stock + Sale movement
  submitted --> cancelled: Customer cancels
  accepted --> cancelled: Release reserved_stock once
```
