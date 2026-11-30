# MinIO S3A Data Lake

## 1. Storage Configuration
- **Service:** `stockali_minio` (S3-compatible object storage at `http://minio:9000`).
- **Format:** Apache Parquet (columnar, compressed, schema-preserving).
- **Access:**
  - Backend Python uses `boto3` + `pyarrow` / `pandas` via `backend/app/lakehouse/storage.py`.
  - Apache Spark 4.3.0 & Scala GraphX use Hadoop AWS `3.5.0` S3A connector (`s3a://stockali-...`) configured in `spark/jobs/common.py`.

## 2. Bucket Layout
| Bucket | Purpose | Key Prefixes |
|---|---|---|
| `stockali-bronze` | Immutable raw event & snapshot Parquet | `events/`, `sales/`, `inventory/` |
| `stockali-silver` | Deduplicated, schema-validated, cleaned Parquet | `events/`, `sales/`, `spark/`, `spark-stream/events/` |
| `stockali-gold` | Business aggregates, ML features, M5, GraphX | `daily_sales/`, `spark/`, `spark/ml_features/{tier}/`, `m5_benchmark/`, `graphx/{type}/latest/` |

## 3. Observability
- `GET /api/v1/observability/status` reports live bucket connectivity, object counts, total bytes, and sample keys for all three Medallion buckets.
