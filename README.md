# STOCKALI

**Demand-Aware Local Commerce & Retail Intelligence Platform** (BTech CSE Data Science Capstone)

STOCKALI connects customers with nearby stores (`2–25 km` PostGIS discovery, price/stock comparison, store-specific shopping lists, pay-at-store pickup reservations) while helping retailers manage inventory (`SELECT ... FOR UPDATE`), demand signals, `F0`–`F3` ML forecasts, and Big Data analytics (Kafka + Apicurio + MinIO Medallion + Spark + Scala GraphX).

---

## Fresh Windows Laptop Setup

### 1. Prerequisites
- **Git for Windows**
- **Docker Desktop for Windows** (with WSL 2 backend enabled and **at least 4 GiB RAM** allocated; **6+ GiB** recommended when running Spark/Kafka/MinIO profiles)
- **Modern browser** (Chrome, Edge, or Firefox)
- *Note:* Do **not** run `pip install` on the Windows host or use a host `.venv`. All backend Python, Django, Celery, pytest, and Spark commands run inside Docker containers.

### 2. Clone & Configure Environment
```powershell
git clone https://github.com/vyutpannasamrat/stockali.git
cd stockali
git checkout main
copy .env.example .env
```
Open `.env` and set strong local values for `SECRET_KEY`, `POSTGRES_PASSWORD`, `MINIO_ROOT_PASSWORD`, and `SEED_DEMO_PASSWORD`. Never commit `.env`.

### 3. Start Core Services (PostgreSQL/PostGIS, Redis, Django, Celery, Next.js)
```powershell
docker compose up -d --build
```
Verify services are healthy:
```powershell
docker compose ps
```

### 4. Run Django Migrations & Static Collection
```powershell
# Apply Django schema migrations (initial baseline: core.0001_initial)
docker compose exec -T django_backend python manage.py migrate --noinput
docker compose exec -T django_backend python manage.py collectstatic --noinput
```

### 5. Optional Big Data & GraphX Profiles (Kafka, Apicurio, MinIO, Spark)
```powershell
docker compose --profile lakehouse --profile streaming --profile spark up -d

# Run Spark batch analytics, ML features, and Scala 2.13 GraphX (local[2] mode)
docker compose exec -T spark python3 /opt/spark-jobs/batch_analytics.py
docker compose exec -T spark python3 /opt/spark-jobs/batch_ml_features.py
docker compose exec -T spark bash -c "tr -d '\r' < /opt/spark-jobs/run_graphx.sh > /tmp/run_graphx.sh && bash /tmp/run_graphx.sh --graph all"
```

---

## Service URLs & Persistent Volumes
- **Frontend (Next.js 15):** `http://localhost:3000`
- **Backend API (Django 5.1.4 + DRF 3.15.2):** `http://localhost:8000`
- **Django Admin:** `http://localhost:8000/django-admin/`
- **OpenAPI Schema:** `http://localhost:8000/openapi.json`
- **Health Check:** `http://localhost:8000/api/v1/health`
- **PostgreSQL 16 + PostGIS 3.5:** `localhost:5432` (persisted in `postgres_data` volume)
- **Redis 7.4 (Cache & Celery Broker):** `localhost:6379`
- **MinIO Console / S3A (`lakehouse` profile):** `http://localhost:9001` / `9000` (`minio_data`)
- **Kafka / Apicurio (`streaming` profile):** `localhost:9092` (`kafka_data`) / `http://localhost:8081`

---

## Verification & Testing
```powershell
# Django API, DB integrity, security & ML integration suite (inside Docker)
docker compose exec -T django_backend pytest -v

# Django production security check
docker compose exec -T django_backend python manage.py check --deploy

# Frontend TypeScript & Vitest checks (inside Docker)
docker compose exec -T frontend npx tsc --noEmit
docker compose exec -T frontend npm test
```

---

## Migration & Architecture Documentation
- See `docs/django-migration/` for full Phase 0–9 migration reports, `FINAL_100_PERCENT_READINESS_REPORT.md`, `FINAL_ACCEPTANCE_LEDGER.csv`, and `PHASE_7_DEPLOYMENT_RUNBOOK.md`.
- Production Django-only deployment compose: `docker-compose.django.prod.yml`.
