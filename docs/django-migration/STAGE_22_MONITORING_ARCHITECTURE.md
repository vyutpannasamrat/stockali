# STOCKALI — STAGE 22: MONITORING ARCHITECTURE

**Date:** 2026-12-09  
**Backend Stack:** Django 5.1.4 + DRF 3.15.2 (Gunicorn on `:8000`)  
**Frontend Stack:** Next.js 15.5.29 + React 19 (`:3000`)

---

## 1. Monitored Services & Probes

| Service | Container | Probe / Endpoint | Metrics / Health Exposed |
| :--- | :--- | :--- | :--- |
| Django API | `stockali_django_backend` | `GET /api/v1/health`, `GET /metrics` | HTTP request counts, latency sum/count, 401/403 auth failures, DB/Redis/MinIO health |
| PostgreSQL + PostGIS | `stockali_db` | `SELECT 1`, `pg_stat_activity` | `stockali_db_up`, `stockali_db_connections` |
| Redis | `stockali_redis` | `PING` via Django health & metrics | `stockali_redis_up` |
| MinIO | `stockali_minio` | `list_buckets()` via S3 client | `stockali_minio_up` |
| Celery Worker | `stockali_celery_worker` | Celery inspect / task state DB | Pipeline & background task status |
| Kafka + Apicurio | `stockali_kafka`, `stockali_apicurio` | `outbox_events`, `dead_letter_events` | `stockali_outbox_events_total`, `stockali_dlq_events_total` |
| Spark / Forecasting | `stockali_spark` | `pipeline_runs` table | `stockali_pipeline_runs_total{status=...}` |
| Next.js Frontend | `stockali_frontend` | HTTP `:3000` health | Availability & SSR/API connectivity |

---

## 2. Prometheus Implementation

- **Django Instrumentation:** `c:\Projects\stockali\backend_django\core\observability.py`
  - `RequestObservabilityMiddleware` tracks per-request method, normalized path, status code, duration in seconds, and increments `stockali_auth_failures_total` on `401`/`403` responses.
  - `prometheus_metrics_view` exposed at `GET /metrics` (`c:\Projects\stockali\backend_django\stockali_django\urls.py`) returns Prometheus text exposition format (`text/plain; version=0.0.4`).
- **Prometheus Scrape Configuration:** `c:\Projects\stockali\deploy\prometheus\prometheus.yml`
  - Scrapes `django_backend:8000/metrics` (`stockali-django-backend`).

---

## 3. Verification

- `GET http://localhost:8000/metrics` returned `HTTP 200` with live database, Redis, MinIO, pipeline run, outbox event, and DLQ gauges.
- `pytest` test `tests/test_stage22_reliability.py::test_stage22_request_id_and_prometheus_metrics` passed.
