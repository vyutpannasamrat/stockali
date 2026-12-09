# Final STOCKALI Architecture

```
Browser (:3000)
   │
   ▼
Next.js 15.5.29 + React 19 (stockali_frontend)
   │  NEXT_PUBLIC_API_URL=http://localhost:8002
   ▼
Django 5.1.4 + DRF 3.15.2 + GeoDjango + Gunicorn (stockali_django_backend :8002)
   ├──► PostgreSQL 16.9 + PostGIS 3.5.2 (stockali_db :5432, 40 managed=True models)
   ├──► Redis 7.4 (stockali_redis :6379, cache + Celery broker/results)
   ├──► Celery Worker (stockali_celery_worker, scheduled & async tasks)
   ├──► MinIO S3 (stockali_minio :9000, bronze/silver/gold + private docs)
   └──► Kafka 3.8.1 (:9092) + Apicurio (:8081) + Spark/GraphX local[2] (stockali_spark)
```
