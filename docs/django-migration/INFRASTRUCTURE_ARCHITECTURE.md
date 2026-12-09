# STOCKALI — Production Infrastructure Architecture

```
Internet (HTTPS 443 / HTTP 80)
   │
   ▼
Caddy 2.9 (stockali_caddy) — Auto-TLS, HSTS, Security Headers
   ├── /api/* ──► Django 5.1.4 + DRF + Gunicorn (stockali_django_backend:8000)
   └── /*     ──► Next.js 15 Production Build (stockali_frontend:3000)

Private Network: stockali_internal (bridge, no DB/Redis ports exposed publicly)
   ├── PostgreSQL 16.9 + PostGIS 3.5.2 (stockali_db, postgres_data volume, ./backups)
   ├── Redis 7.4 Alpine (stockali_redis: cache db0, Celery broker db1, results db2)
   ├── Celery Worker (stockali_celery_worker, --concurrency=2)
   ├── Celery Beat (stockali_celery_beat, 15m pickup expiry + hourly low-stock check)
   └── Lakehouse / Streaming / ML Profiles: MinIO (minio_data), Kafka (kafka_data), Apicurio, Spark (local[2])
```
