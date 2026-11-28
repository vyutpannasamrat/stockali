# STOCKALI — Antigravity Project Rules

## Project Context
STOCKALI is a Demand-Aware Local Commerce & Retail Intelligence Platform.
This is a BTech Computer Science (Data Science) capstone project.
The platform forecasts product demand, monitors inventory, and identifies stockout risk
using real machine learning models evaluated with rigorous metrics.

## Critical Engineering Rules

### Research Integrity (Non-Negotiable)
1. NEVER mix signal tiers (F0, F0+, F1, F2, F3) in the same model training run.
2. NEVER claim synthetic data proves real-world business performance.
3. ALWAYS label synthetic data as [SYNTHETIC] in UI, API responses, and reports.
4. ALWAYS keep "observed sales", "estimated demand", and "unmet demand" as separate fields.
5. NEVER allow test data to be visible during model training (rolling-origin strictly enforced).
6. The key research comparison is F2 vs F0+ — never skip this evaluation.

### Code Quality
7. Every ML model must have a reproducible train + evaluate pipeline with a fixed random seed.
8. Every API endpoint must have a corresponding pytest test.
9. Every schema change must have a corresponding Alembic migration.
10. Pydantic schemas are the contract between frontend and backend — keep them explicit.

### Architecture Rules
11. Backend Python runs INSIDE Docker — do not assume host Python is available.
12. All environment variables come from .env files — never hardcode secrets.
13. The venv at C:\STOCKALI\.venv is broken (created with Windows stub Python) — ignore it.
14. Use `cmd /c` prefix for all shell commands to ensure PATH resolves correctly in the sandbox.

### File Locations
- Backend: `C:\STOCKALI\backend\`
- Frontend: `C:\STOCKALI\frontend\`
- Docker Compose: `C:\STOCKALI\docker-compose.yml`
- Database migrations: `C:\STOCKALI\database\migrations\`
- Agent rules: `C:\STOCKALI\.agents\rules\`

### Forbidden Actions
- Do NOT overwrite the .git directory
- Do NOT delete the .venv directory (user created it; leave it)
- Do NOT run `pip install` on the host — use Docker for backend dependencies
- Do NOT hardcode database passwords anywhere except .env (which is gitignored)
- Do NOT invent customer interaction data and present it as real measurements

## Technology Stack
- Frontend: Next.js 15, TypeScript, Tailwind CSS, shadcn/ui, Recharts, react-leaflet
- Backend: Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic
- Database: PostgreSQL 16 + PostGIS 3 (Docker)
- ML: pandas, numpy, scikit-learn, XGBoost, LightGBM
- Auth: python-jose (JWT) + passlib (bcrypt)
- Testing: pytest + httpx (backend), Vitest (frontend)
- Containers: Docker Compose
