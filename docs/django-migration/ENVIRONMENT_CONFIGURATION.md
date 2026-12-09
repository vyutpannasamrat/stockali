# STOCKALI — Production Environment Configuration

All secrets are loaded from `.env.production` (gitignored). Never commit `.env` or `.env.production`.

| Variable | Required in Prod | Example / Format | Notes |
| --- | --- | --- | --- |
| `ENVIRONMENT` | Yes | `production` | Enables `DEBUG=False`, HSTS, SSL redirect, secure cookies |
| `SECRET_KEY` | Yes | `50+ char random string` | Used for Django signing & HS256 JWT tokens |
| `ALLOWED_HOSTS` | Yes | `stockali.example.com` | Comma-separated hostnames |
| `CORS_ORIGINS` | Yes | `https://stockali.example.com` | Strict allowlist; dev localhost auto-append disabled in prod |
| `APP_DOMAIN` | Yes | `stockali.example.com` | Caddy ACME TLS domain |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | Yes | Strong credentials | PostgreSQL 16 + PostGIS |
| `DATABASE_URL` | Yes | `postgresql://user:pass@db:5432/stockali` | Parsed by `settings.py` (`postgis` engine) |
| `DB_CONN_MAX_AGE` | No (default `60`) | `60` | Persistent DB connection pooling |
| `REDIS_URL`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` | No | `redis://redis:6379/{0,1,2}` | Cache + Celery broker/results |
| `MINIO_ENDPOINT`, `MINIO_ROOT_USER`, `MINIO_ROOT_PASSWORD` | Yes | `http://minio:9000` + secrets | Private object storage & lakehouse |
| `SECURE_HSTS_SECONDS`, `SECURE_SSL_REDIRECT` | No | `31536000`, `true` | Enforced when `ENVIRONMENT=production` |
| `LOG_LEVEL` | No (default `INFO`) | `INFO` | Structured console logging |
