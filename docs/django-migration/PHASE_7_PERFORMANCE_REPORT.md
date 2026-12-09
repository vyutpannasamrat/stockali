# Phase 7 Performance & Resource Report

## Measured API Latency (`n = 5` requests per endpoint, in-container)
| Endpoint | FastAPI (`:8000`) | Django (`:8002`) | Notes |
| --- | --- | --- | --- |
| `GET /api/v1/health` | avg `43.07ms` (max `191.89ms`) | avg `591.01ms` (max `2849.98ms`) | Django max includes cold gunicorn worker import on 1st hit |
| `GET /api/v1/stores?lat=12.9716&lon=77.5946&radius_km=15` | avg `69.75ms` (max `290.12ms`) | avg `45.81ms` (max `90.86ms`) | Warm PostGIS GeoDjango query |
| `GET /api/v1/products?limit=20` | avg `9.97ms` (max `25.65ms`) | avg `366.77ms` (max `1721.08ms`) | Django max includes cold worker; warm calls are ~28ms |
| `GET /api/v1/forecasts/compare` | avg `18.31ms` (max `47.61ms`) | avg `31.03ms` (max `70.09ms`) | 72 `ModelExperiment` rows |
| `GET /api/v1/observability/status` | avg `960.0ms` (max `3568.78ms`) | avg `17.4ms` (max `23.34ms`) | Cached/DB status query |

## Live Container Resource Usage (`docker stats --no-stream`)
| Container | CPU % | Memory Usage | PIDs |
| --- | --- | --- | --- |
| `stockali_django_backend` | `0.01%` | `126.4MiB` | `33` |
| `stockali_celery_worker` | `0.17%` | `122.7MiB` | `3` |
| `stockali_redis` | `0.32%` | `20.04MiB / 128MiB` | `6` |
| `stockali_frontend` | `0.00%` | `1.072GiB` | `123` |
| `stockali_backend` | `6.11%` | `247.1MiB` | `42` |
| `stockali_db` | `0.00%` | `332.2MiB` | `7` |
| `stockali_kafka` | `1.08%` | `368.1MiB / 640MiB` | `93` |
| `stockali_apicurio` | `0.10%` | `236.8MiB / 384MiB` | `42` |
| `stockali_minio` | `0.04%` | `143.8MiB / 384MiB` | `21` |
| `stockali_spark` | `0.00%` | `21.23MiB / 1.25GiB` | `3` |
