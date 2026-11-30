# STOCKALI

**Demand-Aware Local Commerce & Retail Intelligence Platform** (BTech CS Data Science Capstone)

## One-Command Startup (Docker Compose)

```bash
# 1. Configure environment (first time only)
cp .env.example .env

# 2. Start PostgreSQL+PostGIS, FastAPI Backend, and Next.js Frontend
docker compose up -d --build

# 3. Apply Alembic migrations
docker compose exec backend alembic upgrade head

# 4. Seed reproducible synthetic data (seed=42)
docker compose exec backend python -m app.data.generator

# 5. Train F0–F3 ML models, run rolling-origin CV, and generate 7-day forecasts
docker compose exec backend python -m app.ml.pipeline
```

## Service URLs
- **Frontend:** http://localhost:3000
- **Backend API:** http://localhost:8000
- **Swagger Docs:** http://localhost:8000/docs
- **Health Check:** http://localhost:8000/api/v1/health
- **PostgreSQL + PostGIS:** `localhost:5432`

## Demo Accounts (Local Development Only)
Demo accounts (`admin1`, `retailer1`, `customer1`) are seeded only in local development by `python -m app.data.generator` using the password configured via `SEED_DEMO_PASSWORD` (see `.env.example`). Never reuse development credentials in shared or public environments.

## Testing
```bash
# Backend unit & integration tests (inside Docker)
docker compose exec backend pytest tests/ -v

# Frontend typecheck & Vitest tests
cd frontend && pnpm exec tsc --noEmit && pnpm exec vitest run
```

## Documentation
- [Capstone Report, Data Dictionary & Demo Script](docs/CAPSTONE_REPORT.md)
- [M5 Dataset Importer](backend/app/data/m5_importer.py)

## Research Disclaimer
> All forecasting evaluations in this project use **synthetically generated data**.
> Results do not constitute evidence of real-world business performance.
