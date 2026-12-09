# Phase 6 Data Quality & Observability Report

## Persisted Observability Records (`PostgreSQL`)
- **Pipeline Runs (`pipeline_runs`):** `66` total runs across `medallion_bronze_silver_gold`, `kafka_domain_events_to_bronze`, `spark_batch_analytics`, and `scheduled_pipeline_cycle`.
- **Data Quality Checks (`data_quality_checks`):**
  - `bronze`: `24` passed
  - `silver`: `22` passed
  - `gold`: `7` passed
  - Total: `53` checks (`100%` passing).
- **Data Lineage (`data_lineage`):** `222` lineage records linking Bronze → Silver → Gold URIs.
- **Synthetic Dataset Runs (`synthetic_dataset_runs`):** `1` seeded run (`random_seed = 42`).

## Monitoring Endpoints Verified
- `GET /api/v1/observability/status` (`200`) — matches FastAPI `recent_runs_count = 10`
- `GET /api/v1/observability/spark/reconciliation` (`200`)
- `POST /api/v1/observability/outbox/flush` (`200` / RBAC `403`)
