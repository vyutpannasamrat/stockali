# STOCKALI — Final Deployment Readiness Report

## 1. Local & Containerized Stack Verification
- **`docker compose build backend frontend`:** Built cleanly (`openpyxl==3.1.5` included in `backend/requirements.txt`).
- **`docker compose up -d`:** All `7` services running cleanly:
  - `stockali_db` (`postgis/postgis:16-3.5`, healthy)
  - `stockali_backend` (`FastAPI` + `Uvicorn`, port `8000`)
  - `stockali_frontend` (`Next.js 15.5.29`, port `3000`)
  - `stockali_kafka` (`apache/kafka:3.8.1`, healthy)
  - `stockali_apicurio` (`apicurio-registry-mem:2.6.2.Final`, healthy)
  - `stockali_minio` (`MinIO`, ports `9000-9001`)
  - `stockali_spark` (`Spark 4.3.0` + `Scala 2.13 GraphX`)
- **Database Schema:** Alembic migration `0011` (`0011_p0_p1_and_partial_remediation.py`) applied cleanly to head (`0011`).

## 2. Production Compose Configuration ([docker-compose.prod.yml](file:///c:/Projects/stockali/docker-compose.prod.yml))
- Validated syntax via `docker compose -f docker-compose.prod.yml config --quiet` (`PROD_COMPOSE_VALID`).
- **Architecture:** `Caddy 2.9` terminates TLS on ports `80/443`; all internal services (`db`, `backend`, `frontend`, `kafka`, `minio`) communicate strictly over the private `stockali_internal` network.
- **Startup Guards:** Production mode requires strong `SECRET_KEY`, forbids SQLite, forbids wildcard `*` CORS, and disables `/docs` & `/redoc`.

## 3. External Dependencies Required for Live Public Deployment
Public cloud hosting has **not** been provisioned in this local capstone environment and requires:
1. Cloud VPS / managed Kubernetes host and DNS A/AAAA record for Caddy TLS certificate issuance.
2. Production `.env.production` secrets (`POSTGRES_PASSWORD`, `SECRET_KEY`, `MINIO_ROOT_PASSWORD`, `NEXT_PUBLIC_API_URL`).
3. External SMTP / SMS provider credentials if enabling live OTP (`B2C-A-02`) instead of `demo_otp: "123456"`.
4. Optional external Kaggle M5 archive mounted at `/data/raw/m5` to run the 3 skipped M5 benchmark tests.
