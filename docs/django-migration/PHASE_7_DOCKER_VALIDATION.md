# Phase 7 Docker Validation Report

## Compose Configuration Validation
- `docker compose config -q` (`docker-compose.yml`): **PASS** (exit code `0`).
- `docker compose -f docker-compose.django.prod.yml --env-file .env.production.example config -q`: **PASS** (exit code `0`).

## Live Container Inventory (`docker compose ps`)
All 10 services running on `stockali_default`:
- `stockali_db` (`postgis/postgis:16-3.5`) — `Up (healthy)`
- `stockali_redis` (`redis:7.4-alpine`) — `Up (healthy)`
- `stockali_django_backend` (`stockali-django_backend`) — `Up`, port `8002`
- `stockali_celery_worker` (`stockali-celery_worker`) — `Up`, Celery ping `pong` (`1 node online`)
- `stockali_backend` (`stockali-backend`) — `Up`, port `8000` (preserved until Phase 8)
- `stockali_frontend` (`stockali-frontend`) — `Up`, port `3000`
- `stockali_kafka` (`apache/kafka:3.8.1`) — `Up (healthy)`, port `9092`
- `stockali_apicurio` (`apicurio-registry-mem:2.6.2.Final`) — `Up (healthy)`, port `8081`
- `stockali_minio` (`cgr.dev/chainguard/minio`) — `Up`, ports `9000-9001`
- `stockali_spark` (`stockali-spark`) — `Up` (`local[2]`, mem limit `1280m`)
