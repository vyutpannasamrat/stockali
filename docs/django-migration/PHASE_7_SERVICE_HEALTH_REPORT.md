# Phase 7 Service Health Report

| Service | Check Method | Status |
| --- | --- | --- |
| `stockali_db` | `pg_isready` + PostGIS `3.5.2` | Healthy |
| `stockali_redis` | `redis-cli ping` + Django cache set/get | Healthy |
| `stockali_django_backend` | `GET http://localhost:8002/api/v1/health` | HTTP `200` |
| `stockali_celery_worker` | `celery -A stockali_django inspect ping` | `pong` (`1 node online`) |
| `stockali_backend` | `GET http://localhost:8000/api/v1/health` | HTTP `200` |
| `stockali_frontend` | `GET http://localhost:3000/` | HTTP `200` |
| `stockali_kafka` | `kafka-topics.sh --list` | Healthy (`6` app topics) |
| `stockali_apicurio` | `GET http://localhost:8081/apis/registry/v2/groups/default/artifacts` | HTTP `200` |
| `stockali_minio` | boto3 `list_buckets` | Healthy (`3` buckets) |
| `stockali_spark` | `docker compose ps` | `Up` (`local[2]`) |
