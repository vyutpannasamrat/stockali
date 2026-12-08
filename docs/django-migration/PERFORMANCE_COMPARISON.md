# STOCKALI — Performance Comparison (FastAPI vs Parallel Django)

- **FastAPI Baseline (`qa/perf/k6_load.js`):** `1,476` requests, `61.14 req/s`, `0.00%` error, `p50 = 6.34 ms`, `p95 = 18.74 ms`.
- **Django Parallel Stack (`gunicorn` 2 workers + `django-redis` cache + `celery` worker):** `test_django_parity.py` full multi-domain suite (30+ API calls including PostGIS spatial query, MinIO GraphX Parquet read, and Spark reconciliation) completed in `3.51s`.
- **Note:** Full k6 load test against `django_backend:8002` should be executed in Stage D prior to port `8000` cutover.
