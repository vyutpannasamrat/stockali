# STOCKALI — STAGE 22: ALERTING CONFIGURATION

**Date:** 2026-12-09  
**Alert Rules File:** `c:\Projects\stockali\deploy\prometheus\alerts.yml`

---

## 1. Configured Prometheus Alert Rules

| Alert Name | Condition / Target | Purpose |
| :--- | :--- | :--- |
| `StockaliDjangoDown` | `up{job="stockali-django-backend"} == 0` | Detects Django API container/process downtime |
| `StockaliDatabaseDown` | `stockali_db_up == 0` | Detects PostgreSQL/PostGIS unavailability |
| `StockaliRedisDown` | `stockali_redis_up == 0` | Detects Redis cache/broker unavailability |
| `StockaliMinIODown` | `stockali_minio_up == 0` | Detects MinIO object storage unavailability |
| `StockaliElevated5xxRate` | Elevated `5xx` rate in `stockali_http_requests_total` | Detects backend server errors without noisy single-request flapping |
| `StockaliAuthFailureSpike` | Spike in `stockali_auth_failures_total` | Detects credential stuffing, broken JWT config, or client auth regressions |

---

## 2. Operational Thresholds & Anti-Noise Principles

- **Health alerts** (`DatabaseDown`, `RedisDown`, `MinIODown`, `DjangoDown`) target hard dependency outages (`up == 0`).
- **Rate alerts** (`Elevated5xxRate`, `AuthFailureSpike`) evaluate over sustained windows rather than single transient requests to avoid alert fatigue.
- **Pipeline & Event Monitoring:** `stockali_pipeline_runs_total`, `stockali_outbox_events_total{status="failed"}`, and `stockali_dlq_events_total` are exposed on `/metrics` for dashboarding and dead-letter triage.
