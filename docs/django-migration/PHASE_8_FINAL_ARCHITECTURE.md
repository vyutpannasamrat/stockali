# Phase 8 Final STOCKALI Architecture

## Active Runtime Stack (`docker-compose.yml`)
| Layer | Service | Technology | Port | Status |
| --- | --- | --- | --- | --- |
| Frontend | `stockali_frontend` | Next.js 15.5.29 + React 19 + TypeScript | `3000` | `Up` (`NEXT_PUBLIC_API_URL=http://localhost:8002`) |
| Backend API & Admin | `stockali_django_backend` | Django 5.1.4 + DRF 3.15.2 + GeoDjango + Gunicorn | `8002` | `Up (healthy)` (Sole active backend) |
| Background Workers | `stockali_celery_worker` | Celery 5.4 + Redis broker | `8002/tcp` | `Up (healthy)` |
| Database | `stockali_db` | PostgreSQL 16.9 + PostGIS 3.5.2 (`40` `managed=True` models) | `5432` | `Up (healthy)` |
| Cache / Broker | `stockali_redis` | Redis 7.4 Alpine | `6379` | `Up (healthy)` |
| Streaming | `stockali_kafka` + `stockali_apicurio` | Apache Kafka 3.8.1 (KRaft) + Apicurio Registry 2.6.2 | `9092`, `8081` | `Up (healthy)` |
| Lakehouse | `stockali_minio` | MinIO S3 (`stockali-bronze`, `stockali-silver`, `stockali-gold`) | `9000-9001` | `Up` |
| Big Data / GraphX | `stockali_spark` | Apache Spark + Scala GraphX (`local[2]`) | — | `Up` |
