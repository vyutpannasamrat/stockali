# STOCKALI — Independent Performance Audit Report

## Measured Query Count (N+1 Audit) & Latency (`CaptureQueriesContext`)
| Endpoint | Status | SQL Queries | Latency | Assessment |
| --- | --- | --- | --- | --- |
| `GET /api/v1/stores?lat=12.9716&lon=77.5946&radius_km=15` | `200` | `2` | `73.32ms` | No N+1; PostGIS spatial index used |
| `GET /api/v1/products?limit=20` | `200` | `1` | `7.30ms` | Single query; fast |
| `GET /api/v1/inventory/{store_id}` | `200` | `4` | `12.12ms` | `select_related("product")` prevents N+1 |
| `GET /api/v1/forecasts/compare` | `200` | `1` | `16.30ms` | Single query for all `72` experiments |

## Live Container Memory (`docker stats --no-stream`)
`stockali_frontend` `1.293GiB`, `stockali_db` `387.6MiB`, `stockali_kafka` `368.1MiB`, `stockali_django_backend` `304.4MiB`, `stockali_apicurio` `237.7MiB`, `stockali_celery_worker` `207.1MiB`, `stockali_minio` `156.7MiB`, `stockali_redis` `21.87MiB`, `stockali_spark` `21.06MiB`.

## Findings
1. **[LOW] Cold Gunicorn Worker First-Hit Latency:** First request after container boot took `~1.7s–2.8s` due to Python/pandas/GeoDjango module import; subsequent warm requests run in `7ms–73ms`.
