# STOCKALI

Demand-Aware Local Commerce & Retail Intelligence Platform

## Quick Start

```bash
# 1. Copy and configure environment
cp .env.example .env

# 2. Start all services
docker compose up -d

# 3. Wait for DB, run migrations
docker compose exec backend alembic upgrade head

# 4. Seed synthetic data
docker compose exec backend python -m app.data.generator

# 5. Frontend (separate terminal)
cd frontend && pnpm install && pnpm dev
```

## Services
- Frontend: http://localhost:3000
- Backend API: http://localhost:8000
- API Docs: http://localhost:8000/docs
- PostgreSQL: localhost:5432

## Project Structure
```
STOCKALI/
├── backend/        # FastAPI + ML pipeline
├── frontend/       # Next.js 15
├── database/       # Alembic migrations
├── .agents/        # Antigravity project rules
├── docker-compose.yml
└── .env.example
```

## Research Disclaimer
> All forecasting evaluations in this project use **synthetically generated data**.
> Results do not constitute evidence of real-world business performance.

## Signal Tiers
| Tier | Signals |
|------|---------|
| F0 | Sales history |
| F0+ | Sales + inventory |
| F1 | F0+ + views + general searches |
| F2 | F1 + OOS-searches + notify-me |
| F3 | F2 + unavailable pickup |

Key research question: Does F2 outperform F0+ on WAPE and MASE?
