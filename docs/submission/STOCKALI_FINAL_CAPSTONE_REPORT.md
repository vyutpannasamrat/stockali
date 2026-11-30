# STOCKALI — Demand-Aware Local Commerce & Retail Intelligence Platform
## Final-Year BTech CSE (Data Science) Capstone Project Report

> **Research Integrity Notice:** All synthetic retail transactions, store listings, customer interaction signals, and forecasting results in this project are based on synthetically generated data with controlled seasonal and demand patterns (`is_synthetic=True`, `[SYNTHETIC]`). They demonstrate the engineering and machine learning methodology and do not constitute evidence of real-world business performance.

---

## 1. Abstract
Traditional retail point-of-sale (POS) systems record only completed purchases, which are right-censored whenever inventory reaches zero. **STOCKALI** is a demand-aware local commerce and retail intelligence platform built as a BTech Computer Science (Data Science) capstone. It integrates a B2C customer discovery and pickup-reservation web application, a B2B retailer inventory and operations portal, an administrator governance console, a PostgreSQL 16 + PostGIS 3.5 transactional database, an Apache Kafka + Apicurio Registry event pipeline, a MinIO Bronze/Silver/Gold data lakehouse, Apache Spark 4.3.0 batch/streaming analytics (`local[2]` single-node mode), Scala 2.13 Spark GraphX network analytics, and an `F0`–`F3` demand forecasting framework. Evaluated on an Indian synthetic retail ecosystem (`8` states, `24` cities, `569` stores, `1,122` products, `392,274` sales rows, `419,055+` customer events) using fixed-origin rolling cross-validation (`4` folds, `7`-day horizon, `seed=42`), the platform achieves exact Postgres-to-Spark sales reconciliation (`1,415,601` units, `₹193,634,719.71`, `0.0` revenue drift) and demonstrates transparent `F0`–`F3` evaluation without temporal leakage.

## 2. Introduction
Local neighborhood stores (kirana stores, mini-supermarkets, and specialty grocers) lack visibility into lost sales caused by stockouts. Customers who fail to find an item leave without leaving a POS trace. STOCKALI addresses this gap by combining local store discovery and store-pickup reservations with structured capture of pre-purchase and stockout signals (`view`, `search`, `oos_search`, `notify_me`, `unavailable_pickup`) inside a single role-based web platform.

## 3. Problem Statement
1. **Inventory-Censored Demand:** POS history measures *observed sales*, not *true unconstrained demand*.
2. **Siloed Local Commerce:** Everyday customers and small shopkeepers struggle with technical analytics interfaces; operational tools must stay simple while analytical tools require dense telemetry.
3. **Research Leakage & Reproducibility Risks:** Naive lag-feature evaluation leaks test-horizon values, and mixing signal tiers (`F0`–`F3`) invalidates causal ablation comparisons.

## 4. Motivation
By separating operational workflows (light Operational Mode) from analytical workflows (dark Intelligence Mode), enforcing strict signal-tier isolation (`F0` through `F3`), and backing every business action with transactional PostgreSQL locking and outbox-to-Kafka event streaming, STOCKALI serves both as a usable local commerce prototype and a defensible Data Science/Big Data testbed.

## 5. Objectives
1. Deliver end-to-end Customer, Retailer, and Administrator web workflows backed by FastAPI and PostgreSQL/PostGIS.
2. Generate a reproducible, geographically structured Indian synthetic retail ecosystem (`india-ecosystem-v1`) with strict synthetic provenance.
3. Enforce ACID inventory reservations (`SELECT ... FOR UPDATE`), role-based access control (RBAC), and cross-tenant store isolation.
4. Implement an outbox → Apache Kafka → Apicurio → MinIO Bronze/Silver/Gold → Spark 4.3.0 / GraphX 2.13 data engineering pipeline.
5. Evaluate `F0`–`F3` forecasting models (Seasonal Naïve, Croston, SBA, XGBoost, LightGBM) using fixed-origin rolling CV, per-series MASE, and moving-block bootstrap WAPE confidence intervals.

## 6. Scope and Limitations
- **In Scope:** B2C marketplace, PostGIS radius discovery (`2–25` km, default `15` km), store comparison, shopping lists & pay-at-store pickup lifecycle, B2B retailer operations, Admin verification/audit, EN/TE/HI/PA localization, Spark `local[2]` batch/streaming, GraphX, and `F0`–`F3` ML evaluation.
- **Out of Scope / Limitations:** No live payment gateway; OTP contact verification is `[DEMONSTRATION]` (`demo_otp: "123456"`); no dedicated `supplier` user role (`SUP-GAP-01`: supplier attributes live on `CustomRestockCategory` and `RestockRecord`); Spark runs in single-node `local[2]` mode; optional Kaggle M5 CSVs (`data/raw/m5/`) are not bundled in the repository.

## 7. Literature Review
- **Intermittent Demand Forecasting:** Croston (1972) and Syntetos-Boylan Approximation (SBA, 2005) address sporadic demand series where zero-inflated days distort standard exponential smoothing.
- **Scale-Free Error Metrics:** Hyndman & Koehler (2006) introduced Mean Absolute Scaled Error (MASE) to evaluate intermittent series without division-by-zero instability; WAPE provides volume-weighted accuracy across heterogeneous SKUs.
- **Transactional Outbox & Medallion Lakehouse:** Combining database-transactional outbox tables with schema-validated Kafka topics and Bronze/Silver/Gold Parquet layers prevents dual-write inconsistency between OLTP and analytical stores.

## 8. Requirements Analysis
The canonical acceptance ledger ([STOCKALI_MASTER_FEATURE_ACCEPTANCE.csv](file:///c:/Projects/stockali/docs/STOCKALI_MASTER_FEATURE_ACCEPTANCE.csv)) tracks `471` requirements across Customer (`B2C`), Retailer (`B2B`), Shared (`SHR`), Admin (`ADM`), ML (`ML`), and Big Data (`BD`/`STK`) capabilities. As of release: `421` are `IMPLEMENTED & VERIFIED`, `37` are `PARTIALLY IMPLEMENTED` (secondary refinements), `10` are P3 `NOT IMPLEMENTED` optional features (e.g., Flutter app, Redis, external SMS/push), `1` is `NOT APPLICABLE` (`SUP-01`), `1` is `DEMO / SIMULATED` (`B2C-A-02`), and `1` is `UNVERIFIED` (`SEC89-01`).

## 9. System Architecture
STOCKALI uses a Docker Compose multi-service architecture:
- **Frontend:** Next.js 15.5.29 (App Router), React 19.0.9, TypeScript 5.7, Tailwind CSS, Recharts, react-leaflet, Cytoscape.js.
- **Backend:** FastAPI, SQLAlchemy 2 (asyncpg), Pydantic v2, Alembic (`0001`–`0010`).
- **OLTP & Spatial DB:** PostgreSQL 16 + PostGIS 3.5.
- **Streaming & Lakehouse:** Apache Kafka 3.8.1 (KRaft), Apicurio Registry 2.6.2, MinIO S3A (`stockali-bronze`, `stockali-silver`, `stockali-gold`).
- **Compute:** Apache Spark 4.3.0 (`local[2]`, Java 21) + Scala 2.13.18 Spark GraphX.

## 10. Database Design and ER Diagram
PostgreSQL (`public` schema) stores users, stores (with PostGIS `GEOGRAPHY(POINT, 4326)` + GiST index `ix_stores_location_gist`), Indian geography hierarchy (`india_states`, `india_districts`, `india_cities`, `india_localities`), `synthetic_dataset_runs`, products, `store_products` (`current_stock`, `reserved_stock`), `inventory_batches`, `stock_movements`, `sales` (migration `0009` dropped `uq_sales_store_prod_date` to allow multiple intra-day sales), `customer_events`, `restock_requests`, `shopping_lists`, `pickup_requests`, `custom_restock_categories`, `restock_records`, `forecasts`, `model_experiments`, `outbox_events`, `pipeline_runs`, `data_quality_checks`, `data_lineage`, `dead_letter_events`, and `audit_logs`. See [STOCKALI_ARCHITECTURE_DIAGRAMS.md](file:///c:/Projects/stockali/docs/submission/STOCKALI_ARCHITECTURE_DIAGRAMS.md).

## 11. API Architecture
All endpoints are mounted under `/api/v1` via [__init__.py](file:///c:/Projects/stockali/backend/app/api/v1/__init__.py): `health`, `auth`, `stores`, `products`, `inventory`, `sales`, `signals`, `forecasts`, `analytics`, `observability`, `graphs`, `customer`, `retailer`, `admin`, and `datascience`.

## 12. Authentication and Authorization
- **Password Hashing:** `bcrypt` with SHA-256 + base64 pre-hashing (`$sha256-bcrypt$`) in [security.py](file:///c:/Projects/stockali/backend/app/core/security.py) to prevent 72-byte truncation.
- **JWT:** HS256 tokens enforcing `iss`, `aud`, `iat`, `exp`, and `sub`/`role`. Production startup rejects placeholder signing keys (`_require_signing_key()`).
- **RBAC & Tenant Isolation:** `require_roles(...)`, `require_store_access(...)`, and `get_accessible_store_ids(...)` scope retailer/staff queries strictly to owned/assigned stores. Self-registered retailer applicants remain `role="customer"` with `retailer_status="pending"` until Admin approval.

## 13. Indian Synthetic Retail Ecosystem
Implemented in `backend/app/data/india_*.py` (`india_config.py`, `india_geography.py`, `india_stores.py`, `india_catalogue.py`, `india_inventory.py`, `india_transactions.py`, `india_demand.py`, `india_ecosystem.py`) with deterministic UUIDv5 (`det_uuid()`) and `seed=42`. The large-scale run populated `8` states, `22` districts, `24` cities, `163` localities, `560` Indian stores (`569` total with demo stores), `1,100` Indian products (`1,122` total), `25,187` Indian listings (`25,319` total), `368,511` Indian sales (`392,274` total), and `419,055` customer events, tracked in `synthetic_dataset_runs`.

## 14. PostGIS Store Discovery
[stores.py](file:///c:/Projects/stockali/backend/app/api/v1/stores.py) uses `ST_DWithin(location, ST_SetSRID(ST_MakePoint(lon, lat), 4326)::geography, radius_km * 1000)` and `ST_Distance` with `ix_stores_location_gist`. Radius is clamped to `2–25` km (default `15` km; HTTP `422` outside bounds). Supports `store_type`, `in_stock_only`, and GeoJSON output.

## 15. Kafka Event Architecture
Domain mutations (sales, inventory, customer signals, restock requests, pickup lifecycle) write atomically to `outbox_events` in PostgreSQL. `flush_outbox()` publishes validated JSON envelopes to 5 Kafka topics (`stockali.sales.events`, `stockali.inventory.events`, `stockali.customer.events`, `stockali.restock.events`, `stockali.pickup.events`), validated against 6 schemas registered in Apicurio Registry. Invalid payloads route to `dead_letter_events`.

## 16. Bronze/Silver/Gold Data Pipeline
- **Bronze:** Raw schema-validated Kafka events partitioned by `event_date` and `event_type` in `s3a://stockali-bronze/events/`.
- **Silver:** Deduplicated by `event_id` and bot-filtered in `s3a://stockali-silver/events/` and `spark-stream/events/`.
- **Gold:** Daily/weekly sales, daily inventory, OOS/restock aggregates, `F0`–`F3` ML feature tables, and GraphX networks in `s3a://stockali-gold/`.

## 17. Spark Processing
Apache Spark 4.3.0 runs in `local[2]` single-node mode (`stockali_spark`, `1.25 GiB` container limit). [batch_analytics.py](file:///c:/Projects/stockali/spark/jobs/batch_analytics.py) uses JDBC streaming (`read_pg_jdbc()`) to aggregate `392,274` sales rows and `426,960` daily inventory rows, reconciling to `1,415,601` units and `₹193,634,719.71` (`revenue_diff: 0.0`) against PostgreSQL. [common.py](file:///c:/Projects/stockali/spark/jobs/common.py) enforces `spark.sql.sources.partitionOverwriteMode=dynamic`.

## 18. GraphX Analysis
Compiled Scala 2.13.18 Spark GraphX engine (`stockali-graphx_2.13-0.1.0.jar`) builds three networks:
1. `ProductAssociationGraph`: `1,122` vertices, `6,722` edges (session co-occurrence, PageRank, LabelPropagation).
2. `StoreProductGraph`: `1,691` vertices (`569` stores + `1,122` products), `25,319` edges.
3. `CustomerInterestGraph`: Refactored to distributed RDD + `PartitionStrategy.EdgePartition2D` + `StorageLevel.MEMORY_AND_DISK` + distributed `leftOuterJoin`, producing `277,398` SHA-256 pseudonymized session/product vertices and `499,411` weighted edges in `110.0s` at `55.2%` container memory (`707 MiB / 1.25 GiB`).

## 19. F0–F3 Research Design
Strict signal-tier isolation (never mixed in one training run):
- **F0:** Observed sales history, calendar (`is_weekend` excludes Friday: `dayofweek >= 5`), and price/promo.
- **F0+:** `F0` + inventory/stockout availability (`closing_stock_lag_1`, `stockout_days_7/28`, `stock_to_sales_ratio`).
- **F1:** `F0+` + normalized views, searches, unique sessions.
- **F2:** `F1` + out-of-stock searches (`oos_searches_7/28`) and `notify_me` requests.
- **F3:** `F2` + `unavailable_pickup` events.

## 20. Feature Engineering
`build_fixed_origin_horizon_features()` computes lags (`1, 7, 14, 28`) and rolling statistics (`7, 14, 28`) strictly from data up to the forecast origin `last_date`, preventing test-horizon leakage. `batch_ml_features.py` also materializes tier-isolated Parquet feature sets in MinIO Gold.

## 21. Forecasting Methodology
Models trained with `random_seed=42`: Seasonal Naïve, Croston, SBA, XGBoost, and LightGBM. Missing forecasts return explicit `forecast_status="unavailable"` (`suggested_reorder_qty=0`) rather than fabricated fallbacks.

## 22. Evaluation Protocol and Baselines
Fixed-origin rolling cross-validation (`4` folds, `7`-day horizon) in [pipeline.py](file:///c:/Projects/stockali/backend/app/ml/pipeline.py) and [evaluation.py](file:///c:/Projects/stockali/backend/app/ml/evaluation.py), using:
- **WAPE** with moving-block bootstrap (`block_size=7`) 95% confidence intervals.
- **Per-series MASE** (`per_series_mase()`), macro-averaged across valid series (`evaluation_status="valid"`, nullable metrics when denominator is zero).

## 23. Experimental Results
Measured results from `GET /api/v1/forecasts/compare` (`[SYNTHETIC]` dataset, `random_seed=42`, `4` folds, `7`-day horizon):

| Model | Tier | WAPE (%) | MASE | 95% Bootstrap CI |
|---|---|---:|---:|---|
| Croston | F0 | 42.65% | 0.785 | [40.88, 44.77] |
| LightGBM | F0 | 40.63% | 0.758 | [39.23, 42.27] |
| LightGBM | F0+ | 44.60% | 0.808 | [40.85, 48.36] |
| LightGBM | F2 | 42.80% | 0.785 | — |
| LightGBM | F3 | 42.68% | — | — |
| XGBoost | F0+ | 56.45% | 1.047 | — |
| XGBoost | F2 | 42.91% | 0.787 | — |
| XGBoost | F3 | 42.83% | 0.784 | [41.47, 44.62] |

*Honest observation:* Because the evaluation target is observed (inventory-censored) sales on a synthetic panel, `F0+` / `F2` / `F3` show small or mixed deltas depending on series coverage (`n_series=22` vs `132`), and are reported transparently without selective filtering.

## 24. System Implementation
Backend services run in Python 3.12 inside Docker (`stockali_backend`), frontend runs in Node/Next.js 15 (`stockali_frontend`), with Pydantic v2 schemas as the typed API contract.

## 25. User Interface and Workflows
- **Operational Mode (Light):** Customer 5-item mobile-first navigation (`Home`, `Explore`, `Shopping List`, `Orders`, `Profile`), store comparison, unconfirmed-availability warnings; Retailer operational overview (`Pending Pickup Orders`, `Low-Stock Products`, `Recent Sales`, `Restock Actions`), `Simple Mode` toggle; Admin `ConfirmDialog` for destructive actions.
- **Intelligence Mode (Dark):** Deep navy/slate surfaces with electric cyan/blue accents across `/forecasts`, `/signals`, `/research`, `/dashboard/command-center`, and `/dashboard/graph-explorer`.
- **Localization:** Full EN/TE/HI/PA support (`80+` synchronized keys in [i18n.tsx](file:///c:/Projects/stockali/frontend/src/lib/i18n.tsx)).

## 26. Testing Methodology and Actual Results
- **Backend (`pytest`):** `48` non-M5 tests verified passing (`test_api`, `test_evaluation`, `test_forecasters`, `test_graphx_phase3`, `test_health`, `test_india_ecosystem`, `test_phase_a_remediation`, `test_phase_b_remediation`, `test_phase_c_remediation`, `test_security_acceptance`, `test_spark_phase2`, `test_streaming_lakehouse`, `test_v3_complete_platform`), plus `3` M5 tests cleanly skipped.
- **Fresh DB Migration:** Isolated `stockali_mig_test` upgraded `0001` → `0010 (head)` cleanly.
- **Frontend:** `tsc --noEmit` (`0` errors), `vitest run` (`15/15` passed across 4 test files), `next build` (`20/20` routes).

## 27. Limitations
Synthetic data cannot prove real-world retail revenue lift; Spark/GraphX run in single-node `local[2]` mode; `B2C-A-02` OTP verification is `[DEMONSTRATION]`; Kaggle M5 CSVs are absent; `SUP-01` supplier portal is out of scope (`CustomRestockCategory` models supplier metadata).

## 28. Future Work
Live SMS/SMTP gateway integration, multi-worker distributed Spark/Kubernetes deployment, Kaggle M5 benchmarking when external files are mounted, and optional dedicated supplier portal if a `supplier` role is added.

## 29. Conclusion
STOCKALI delivers a reproducible, secure, role-based local commerce platform paired with an end-to-end Lakehouse, GraphX, and `F0`–`F3` ML evaluation pipeline.

## 30. References
1. Croston, J. D. (1972). *Forecasting and stock control for intermittent demands*. Operational Research Quarterly, 23(3), 289–303.
2. Syntetos, A. A., & Boylan, J. E. (2005). *The accuracy of intermittent demand estimates*. International Journal of Forecasting, 21(2), 303–314.
3. Hyndman, R. J., & Koehler, A. B. (2006). *Another look at measures of forecast accuracy*. International Journal of Forecasting, 22(4), 679–688.
4. PostGIS Project Documentation (PostGIS 3.5 Geography & Spatial Indexing).
5. Apache Spark 4.3.0 & GraphX Programming Guide.
