# Phase 6 Spark & Scala GraphX Validation

## Execution Mode (Honest Disclosure)
- `spark/jobs/run_graphx.sh` executes `spark-submit --class com.stockali.graphx.StockaliGraphXMain --master "${SPARK_MASTER:-local[2]}"` using `/opt/spark-jars/stockali-graphx_2.13-0.1.0.jar` inside `stockali_spark`.
- **Spark runs in single-container `local[2]` mode (`--driver-memory 640m`), NOT a multi-node distributed production Spark cluster.**

## Verified GraphX & Spark Integrations
- **PySpark Jobs (`spark/jobs/`):** `batch_analytics.py`, `batch_events.py`, `batch_m5.py`, `batch_ml_features.py`, `streaming_events.py`.
- **Scala GraphX Artifacts in MinIO (`stockali-gold/graphx/`):**
  - `graphx/runs/`
  - `graphx/store-product/latest/{vertices,edges,communities}/`
  - `graphx/customer-interest/latest/communities/`
  - `graphx/product-association/latest/`
- **Django GraphX & Spark Observability Endpoints Verified (`pytest`):**
  - `GET /api/v1/graphs`, `/graphs/runs`, `/graphs/store-product/{summary,vertices,edges,communities,subgraph}` (`200`)
  - `GET /api/v1/observability/status` (`200`, `recent_runs_count = 10` matching FastAPI)
  - `GET /api/v1/observability/spark/reconciliation` (`200`)
