# STOCKALI

**Demand-Aware Local Commerce & Retail Intelligence Platform** (BTech CSE Data Science Capstone)

STOCKALI connects customers with nearby stores (`2–25 km` PostGIS discovery, price/stock comparison, store-specific shopping lists, pay-at-store pickup reservations) while helping retailers manage inventory (`SELECT ... FOR UPDATE`), demand signals, `F0`–`F3` ML forecasts, and Big Data analytics (Kafka + Apicurio + MinIO Medallion + Spark + Scala GraphX).

---

## Fresh Windows Laptop Setup

### 1. Prerequisites
- **Git for Windows**
- **Docker Desktop for Windows** (with WSL 2 backend enabled and **at least 4 GiB RAM** allocated; **6+ GiB** recommended when running Spark/Kafka/MinIO profiles)
- **Modern browser** (Chrome, Edge, or Firefox)
- *Note:* Do **not** run `pip install` on the Windows host or use a host `.venv`. All backend Python, Alembic, pytest, and Spark commands run inside Docker containers.

### 2. Clone & Configure Environment
```powershell
git clone https://github.com/vyutpannasamrat/stockali.git
cd stockali
git checkout remediation-master
copy .env.example .env
```
Open `.env` and set strong local values for `SECRET_KEY`, `POSTGRES_PASSWORD`, `MINIO_ROOT_PASSWORD`, and `SEED_DEMO_PASSWORD` (used to seed local `admin1`, `retailer1`, and `customer1` demo accounts). Never commit `.env`.

### 3. Start Core Services (PostgreSQL/PostGIS, Backend, Frontend)
```powershell
docker compose up -d --build
```
Verify services are healthy:
```powershell
docker compose ps
```

### 4. Run Database Migrations & Seed Data
```powershell
# Apply Alembic migrations (0001 -> 0010 head)
docker compose exec -T backend alembic upgrade head
docker compose exec -T backend alembic current

# Seed V3 platform demo accounts & synthetic retail ecosystem (seed=42)
docker compose exec -T backend python -m app.seed_v3
docker compose exec -T backend python -m app.data.india_ecosystem --scale large --seed 42
```

### 5. Optional Big Data & GraphX Profiles (Kafka, Apicurio, MinIO, Spark)
```powershell
docker compose --profile lakehouse --profile streaming --profile spark up -d

# Run Spark batch analytics, ML features, and Scala 2.13 GraphX
docker compose exec -T spark python3 /opt/spark-jobs/batch_analytics.py
docker compose exec -T spark python3 /opt/spark-jobs/batch_ml_features.py
docker compose exec -T spark bash -c "tr -d '\r' < /opt/spark-jobs/run_graphx.sh > /tmp/run_graphx.sh && bash /tmp/run_graphx.sh --graph all"
```

---

## Service URLs & Persistent Volumes
- **Frontend:** `http://localhost:3000`
- **Backend API & Swagger Docs:** `http://localhost:8000` / `http://localhost:8000/docs`
- **Health Check:** `http://localhost:8000/api/v1/health`
- **PostgreSQL + PostGIS:** `localhost:5432` (persisted in `postgres_data` Docker volume)
- **MinIO Console / S3A (optional `lakehouse` profile):** `http://localhost:9001` / `9000` (`minio_data`)
- **Kafka / Apicurio (optional `streaming` profile):** `localhost:9092` (`kafka_data`) / `http://localhost:8081`

---

## Verification & Testing
```powershell
# Core backend regression suites (inside Docker)
docker compose exec -T backend pytest tests/test_health.py tests/test_api.py tests/test_evaluation.py tests/test_forecasters.py tests/test_india_ecosystem.py tests/test_phase_a_remediation.py tests/test_phase_b_remediation.py tests/test_phase_c_remediation.py tests/test_security_acceptance.py tests/test_v3_complete_platform.py tests/test_graphx_phase3.py -v

# Full backend suite (requires fresh batch_analytics.py / M5 CSVs in data/raw/m5/)
docker compose exec -T backend pytest tests/ -v --tb=short

# Frontend TypeScript & Vitest checks (inside Docker)
docker compose exec -T frontend npx tsc --noEmit
docker compose exec -T frontend npx vitest run
```

---

## Current Project Status & Unfinished Tasks
- **Branch:** `remediation-master` (capstone baseline tagged `v1.0.0-capstone`).
- **Completed:** Customer, Retailer, and Admin portals; Dual-Layer light/dark UX; EN/TE/HI/PA localization; PostGIS discovery; `FOR UPDATE` reservation locking; Kafka/Apicurio/MinIO/Spark/GraphX pipeline; `F0`–`F3` ML evaluation; performance engineering; production Docker/Caddy deployment prep.
- **Unfinished / Deferred Items:**
  - The complete feature audit records 38 partially implemented requirements and 10 not implemented requirements (P3). See the Complete Feature Audit and Feature Traceability CSV for the full breakdown.
  - The following six P0/P1 items are priority UI/automation refinements: `B2B-A-01`, `B2B-A-03` (UI new-store form), `B2B-A-04` (MinIO document upload), `B2B-C-04` (store-scoped custom products), `B2B-C-14` (`.xlsx` Excel import), and `B2B-N-13` (scheduled pickup auto-expiry).
  - `test_spark_phase2.py::test_observability_includes_spark_and_reconciliation` fails during cumulative full-suite pytest runs due to `pipeline_runs` `LIMIT 15` displacement; 3 M5 tests skip unless optional Kaggle M5 CSVs are placed in `data/raw/m5/`.
  - `docs/FINAL_TEST_EVIDENCE.md` and Report Section 23 mixed-`n_series` table (`4` vs `22` vs `132`) need final polish; live cloud/domain deployment awaits owner VPS and domain credentials.
---

## Key Documentation
- [Final Capstone Report](docs/submission/STOCKALI_FINAL_CAPSTONE_REPORT.md)
- [Setup & Reproducibility Guide](docs/submission/STOCKALI_SETUP_AND_REPRODUCIBILITY_GUIDE.md)
- [Production Deployment Guide](docs/PRODUCTION_DEPLOYMENT_GUIDE.md)
- [Performance Engineering Report](STOCKALI_PERFORMANCE_ENGINEERING_REPORT.md)
- [Complete Feature Audit](docs/STOCKALI_COMPLETE_FEATURE_AUDIT.md) & [Feature Traceability CSV](docs/STOCKALI_FEATURE_TRACEABILITY.csv)
- [Frontend 21st.dev Performance Standards](docs/FRONTEND_PERFORMANCE_STANDARDS.md)

---

## Research Disclaimer
> All forecasting evaluations and synthetic retail records in this project use **synthetically generated data** (`[SYNTHETIC]`). Results demonstrate methodology and do not constitute evidence of real-world business performance.
