# STOCKALI — Reproducibility & Setup Guide

## 1. Prerequisites
- Docker Desktop (with Compose v2) with at least 4 GiB RAM allocated for core + Big Data profiles
- Git
- Modern browser (Chrome / Edge / Firefox)

## 2. Environment Variables
Copy `.env.example` to `.env` in the repository root and configure your local development values:
- `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`
- `SECRET_KEY` (must be a non-placeholder random string)
- `SEED_DEMO_PASSWORD` (local development password for seeded `admin1`, `retailer1`, `customer1` accounts — never commit `.env`)
- `MINIO_ROOT_USER`, `MINIO_ROOT_PASSWORD`
- `NEXT_PUBLIC_API_URL` (default `http://localhost:8000`)

## 3. Core Startup (PostgreSQL/PostGIS, Backend, Frontend)
```bash
git clone <repo-url> stockali
cd stockali
docker compose up -d --build
```
- Frontend: `http://localhost:3000`
- Backend API & OpenAPI Docs: `http://localhost:8000/docs`

## 4. Database Initialization & Migrations
Run Alembic migrations (`0001` through `0010`) inside the backend container:
```bash
docker compose exec -T backend alembic upgrade head
docker compose exec -T backend alembic current
```

## 5. Demo Accounts & Synthetic Dataset Setup
Seed the core V3 demo platform and Indian synthetic retail ecosystem (`[SYNTHETIC]`, `seed=42`):
```bash
docker compose exec -T backend python -m app.seed_v3
docker compose exec -T backend python -m app.data.india_ecosystem --scale large --seed 42
```
Demo accounts created use the password configured in `SEED_DEMO_PASSWORD` in your `.env` file (`admin1`, `retailer1`, `customer1`).

## 6. Big Data & GraphX Profiles (Kafka, Apicurio, MinIO, Spark)
Start the optional Big Data services:
```bash
docker compose --profile lakehouse --profile streaming --profile spark up -d
```
Run Spark batch analytics, ML feature generation, and Scala 2.13 GraphX:
```bash
docker compose exec -T spark python3 /opt/spark-jobs/batch_analytics.py
docker compose exec -T spark python3 /opt/spark-jobs/batch_ml_features.py
docker compose exec -T spark bash -c "tr -d '\r' < /opt/spark-jobs/run_graphx.sh > /tmp/run_graphx.sh && bash /tmp/run_graphx.sh --graph all"
```

## 7. Verification & Test Commands
```bash
# Backend suite (in Docker)
docker compose exec -T backend pytest tests/ -v --tb=short

# Frontend TypeScript, Vitest & Production Build (in Docker)
docker compose exec -T frontend npx tsc --noEmit
docker compose exec -T frontend npx vitest run
docker compose exec -T frontend npx next build
```

## 8. Troubleshooting
- **Host Python venv:** Do not use host `.venv`; run all Python/pytest commands inside `docker compose exec -T backend`.
- **M5 Benchmark Tests Skipped:** Expected when optional Kaggle M5 CSVs are not placed in `data/raw/m5/`.
- **Spark Memory:** `spark` service runs in `local[2]` single-node mode with `1.25 GiB` container limit; run `CustomerInterestGraph` in its own JVM invocation (`--graph customer-interest`) if memory is constrained.
