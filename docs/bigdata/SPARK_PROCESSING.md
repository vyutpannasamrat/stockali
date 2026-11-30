# Apache Spark Processing (Batch & Structured Streaming)

## 1. Runtime Environment
- **Container:** `stockali_spark` (Eclipse Temurin 21 JRE + Python 3.12 + Apache Spark `4.3.0` + Hadoop AWS `3.5.0` S3A).
- **Execution Mode:** Single-node `local[2]` (`spark/jobs/common.py`). Not a multi-node cluster.
- **Invocation:** Always execute via `docker exec stockali_spark python3 /opt/spark-jobs/<job>.py` so `common.build_spark_session()` injects `/opt/spark-jars/*` and S3A credentials.

## 2. Spark Jobs (`spark/jobs/`)
| Script | Mode | Purpose |
|---|---|---|
| `batch_analytics.py` | Batch | Reads Bronze/PostgreSQL snapshots, writes Silver & Gold `spark/daily_sales/`, records `PipelineRun`, `DataQualityCheck`, `DataLineage`. |
| `batch_events.py` | Batch | Deduplicates and aggregates event streams into Silver/Gold Parquet. |
| `batch_ml_features.py` | Batch | Computes rolling window/lag features per signal tier (`F0`, `F0_plus`, `F1`, `F2`, `F3`) with strict tier isolation. |
| `batch_m5.py` | Batch | Processes Kaggle M5 benchmark data into `m5_benchmark/daily_store_category_sales/` with `is_synthetic=False`. |
| `streaming_events.py` | Structured Streaming | Consumes Kafka topics via consumer group `stockali-spark-streaming`, deduplicates on `event_id`, writes to `s3a://stockali-silver/spark-stream/events/`. |
