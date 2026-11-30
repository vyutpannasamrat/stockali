# Pipeline Scheduling & Automation

## 1. Lightweight Orchestrator (`backend/app/streaming/scheduler.py`)
To respect the `3.718 GiB` host RAM budget without adding Airflow, Prefect, or Redis, STOCKALI uses an **in-process asyncio orchestrator with overlap protection and PostgreSQL run tracking**:
- **API Trigger:** `POST /api/v1/observability/scheduler/run?include_medallion=true` (RBAC: `retailer` or `admin`).
- **Optional Background Cron Loop:** Controlled by environment variables in `backend/app/core/config.py`:
  - `PIPELINE_SCHEDULER_ENABLED` (default `false` so tests remain deterministic)
  - `PIPELINE_SCHEDULER_INTERVAL_SECONDS` (default `900` = 15 minutes)
- **Overlap Protection:** Uses `asyncio.Lock` (`_scheduler_lock`). If a cycle is already running, concurrent triggers immediately return `{"status": "skipped_overlap"}` instead of spawning duplicate work.

## 2. Execution Steps per Cycle
1. Create a `PipelineRun` row (`pipeline_name="scheduled_pipeline_cycle"`, `stage="orchestrator"`, `status="running"`).
2. Flush pending/failed `outbox_events` to Kafka (`flush_outbox`).
3. Consume Kafka domain events into MinIO Bronze Parquet with `event_id` deduplication (`consume_and_persist_events`).
4. Optionally run Bronze -> Silver -> Gold Medallion aggregation (`run_medallion_pipeline`).
5. Update `PipelineRun` with `status="succeeded"` (or `"failed"` + `error_message`), `records_in`, `records_out`, `duplicates_dropped`, `dlq_count`, `finished_at`, and `metadata_json`.

## 3. Spark & GraphX Batch Scheduling
Spark and GraphX batch jobs run inside `stockali_spark` on demand or via host cron:
- `docker exec stockali_spark python3 /opt/spark-jobs/batch_analytics.py`
- `docker exec stockali_spark python3 /opt/spark-jobs/batch_ml_features.py`
- `docker exec stockali_spark bash /opt/spark-jobs/run_graphx.sh`
