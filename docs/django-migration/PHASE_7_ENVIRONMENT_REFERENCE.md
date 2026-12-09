# Phase 7 Environment Variable Reference

All secrets live in `.env` (gitignored) or `.env.production` (gitignored). Templates are provided in `.env.example`, `.env.production.example`, and `frontend/.env.example`.

| Variable | Service(s) | Purpose |
| --- | --- | --- |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | `db`, `django_backend`, `celery_worker`, `spark` | PostgreSQL 16 + PostGIS connection |
| `DATABASE_URL` | `django_backend`, `celery_worker`, `backend` | Full PostgreSQL connection URI |
| `SECRET_KEY` | `django_backend`, `celery_worker`, `backend` | Django cryptographic key & HS256 JWT signing key |
| `ALGORITHM`, `JWT_ISSUER`, `JWT_AUDIENCE`, `ACCESS_TOKEN_EXPIRE_MINUTES` | `django_backend` | JWT token verification parameters |
| `ENVIRONMENT` | `django_backend` | `development` (`DEBUG=True`) or `production` (`DEBUG=False`, HSTS/SSL) |
| `CORS_ORIGINS` | `django_backend` | Comma-separated allowed frontend origins |
| `REDIS_URL`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` | `django_backend`, `celery_worker` | Redis cache (`db 0`), Celery broker (`db 1`), results (`db 2`) |
| `MINIO_ENDPOINT`, `MINIO_ROOT_USER`, `MINIO_ROOT_PASSWORD` | `django_backend`, `minio`, `spark` | S3-compatible lakehouse & private document storage |
| `KAFKA_BOOTSTRAP_SERVERS`, `APICURIO_REGISTRY_URL` | `django_backend`, `kafka`, `apicurio`, `spark` | Event streaming and schema registry |
| `NEXT_PUBLIC_API_URL` | `frontend` | Centralized API base (`http://localhost:8000` FastAPI or `http://localhost:8002` Django) |
