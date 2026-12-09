# STOCKALI — Production Deployment Guide

**Target Stack:** Caddy 2.9 TLS Reverse Proxy → Next.js 15 (`Dockerfile.prod`) + Django 5.1.4 / Gunicorn (`:8000`) + Celery Worker + Celery Beat → PostgreSQL 16.9 / PostGIS 3.5.2 + Redis 7.4 (+ optional Kafka, Apicurio, MinIO, Spark profiles).

> [!IMPORTANT]
> Production deployment to a public VPS/domain requires external infrastructure credentials (VPS host, DNS A/AAAA records for Caddy Let's Encrypt TLS, and `.env.production` secrets) which are not provisioned in this local workspace.

## 1. Pre-Deployment Verification (Verified Locally)
- `docker compose -f docker-compose.django.prod.yml --env-file .env.production.example config -q` → **exit 0**
- `python manage.py check --deploy` (`ENVIRONMENT=production`) → **0 issues**
- `python manage.py collectstatic --noinput` → **171 static files**
- `pytest -v` → **24 / 24 passed**
- GitHub Actions CI configured in `.github/workflows/stockali-ci.yml`.

## 2. Production Deployment Steps
1. Copy `.env.production.example` to `.env.production` on the target host and populate strong random values for `SECRET_KEY` (>= 50 chars), `POSTGRES_PASSWORD`, `MINIO_ROOT_PASSWORD`, `APP_DOMAIN`, and `CORS_ORIGINS`.
2. Build and start the private-network production stack:
   ```sh
   docker compose -f docker-compose.django.prod.yml --env-file .env.production up -d --build
   ```
3. Run schema migrations and static collection:
   ```sh
   docker compose -f docker-compose.django.prod.yml exec django_backend python manage.py migrate --noinput
   docker compose -f docker-compose.django.prod.yml exec django_backend python manage.py collectstatic --noinput
   docker compose -f docker-compose.django.prod.yml exec django_backend python manage.py check --deploy
   ```
4. Verify Caddy TLS and health endpoints (`https://$APP_DOMAIN/api/v1/health`).

## 3. Scaling & Resource Baseline
- Minimum host spec: **4 vCPU / 8 GiB RAM** (when running core + lakehouse + streaming + spark).
- Django Gunicorn workers: `2 * CPU + 1` behind Caddy; persistent DB connections (`DB_CONN_MAX_AGE=60`, `CONN_HEALTH_CHECKS=True`).
- Spark scaling: currently `local[2]`; scale to standalone/YARN/EMR cluster for multi-node workloads.
