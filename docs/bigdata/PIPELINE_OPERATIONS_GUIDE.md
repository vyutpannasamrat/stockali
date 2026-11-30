# Pipeline Operations Guide

## 1. Health & Observability Endpoints
- **Live Observatory:** `GET /api/v1/observability/status` — reports MinIO buckets, Kafka partition lag, Apicurio schemas, Spark status, Scheduler state, Outbox counts, DLQ count, recent `PipelineRun` rows, `DataQualityCheck` results, and `DataLineage`.
- **Spark Reconciliation:** `GET /api/v1/observability/spark/reconciliation` — verifies PostgreSQL vs. Spark Gold sales parity.
- **Manual Pipeline Trigger:** `POST /api/v1/observability/scheduler/run` (retailer/admin JWT required).
- **UI:** `/dashboard/command-center` and `/dashboard/graph-explorer`.

## 2. Common CLI Operations (Docker)
- **Run Spark Batch Analytics:**
  `docker exec stockali_spark python3 /opt/spark-jobs/batch_analytics.py`
- **Run Spark ML Feature Pipeline:**
  `docker exec stockali_spark python3 /opt/spark-jobs/batch_ml_features.py`
- **Run Scala GraphX Pipeline:**
  `docker exec stockali_spark bash /opt/spark-jobs/run_graphx.sh`
- **Run Big Data Test Suites:**
  `docker exec stockali_backend pytest tests/test_streaming_lakehouse.py tests/test_spark_phase2.py tests/test_graphx_phase3.py -v`

## 3. Troubleshooting
- **Reconciliation shows `Sync Needed`:** New sales were committed to PostgreSQL since the last Spark batch run. Re-run `batch_analytics.py` in `stockali_spark`.
- **Outbox events stuck in `pending`:** Trigger `POST /api/v1/observability/outbox/flush` or `POST /api/v1/observability/scheduler/run`.
- **DLQ non-zero:** Inspect `dead_letter_events` in PostgreSQL or `stockali.events.dlq` in Kafka for the `error_reason` (typically Apicurio JSON Schema mismatch).
