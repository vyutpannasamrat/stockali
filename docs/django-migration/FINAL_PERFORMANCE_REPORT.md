# Final Performance Report

## API Latency Comparison (`n = 5` in-container requests)
| Endpoint | Baseline FastAPI (`:8000`) | Final Django (`:8002`) |
| --- | --- | --- |
| `GET /api/v1/health` | avg `43.07ms` (max `191.89ms`) | avg `591.01ms` (max `2849.98ms` cold worker) |
| `GET /api/v1/stores?lat=12.9716&lon=77.5946&radius_km=15` | avg `69.75ms` (max `290.12ms`) | avg `45.81ms` (max `90.86ms`) |
| `GET /api/v1/products?limit=20` | avg `9.97ms` (max `25.65ms`) | avg `366.77ms` (max `1721.08ms` cold worker) |
| `GET /api/v1/forecasts/compare` | avg `18.31ms` (max `47.61ms`) | avg `31.03ms` (max `70.09ms`) |
| `GET /api/v1/observability/status` | avg `960.0ms` (max `3568.78ms`) | avg `17.4ms` (max `23.34ms`) |

## Resource Footprint (`docker stats --no-stream`)
`stockali_django_backend` (`126.4MiB`), `stockali_celery_worker` (`122.7MiB`), `stockali_redis` (`20.04MiB`), `stockali_db` (`332.2MiB`), `stockali_frontend` (`1.072GiB`), `stockali_kafka` (`368.1MiB`), `stockali_apicurio` (`236.8MiB`), `stockali_minio` (`143.8MiB`), `stockali_spark` (`21.23MiB`).
