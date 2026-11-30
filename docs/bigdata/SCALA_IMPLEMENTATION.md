# Scala 2.13.18 & GraphX Implementation

## 1. Build & Packaging
- **Scala Version:** `2.13.18` compiled for Apache Spark `4.3.0` (`stockali-graphx_2.13-0.1.0.jar`).
- **Launcher:** `/opt/spark-jobs/run_graphx.sh` inside `stockali_spark` invokes `spark-submit` with `--jars /opt/spark-jars/*` and S3A MinIO configuration.
- **Output Format:** Writes Gold Parquet (`vertices/`, `edges/`, `communities/`) directly to `s3a://stockali-gold/graphx/<graph_type>/latest/`.

## 2. API Serving Integration
- FastAPI serves the precomputed GraphX Parquet outputs via `backend/app/api/v1/graphs.py`:
  - `GET /api/v1/graphs` (catalog)
  - `GET /api/v1/graphs/{graph_type}/summary`
  - `GET /api/v1/graphs/{graph_type}/vertices`
  - `GET /api/v1/graphs/{graph_type}/edges`
  - `GET /api/v1/graphs/{graph_type}/communities`
  - `GET /api/v1/graphs/{graph_type}/subgraph`
  - `GET /api/v1/graphs/{graph_type}/vertices/{id}/neighbors`
- **Access Control:** Dashboard-only RBAC (`retailer` / `admin`); unauthenticated (`401`) and `customer` (`403`) requests are rejected.
