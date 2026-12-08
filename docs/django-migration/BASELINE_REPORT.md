# STOCKALI — Phase 0/1 Baseline Report (FastAPI → Django Migration)

**Repository:** `C:\Projects\stockali` (`main`, commit `3285d46` + parallel `backend_django/` foundation)  
**Authoritative Operational DB:** PostgreSQL `16.9` + PostGIS `3.5` (`stockali_db`, `40` tables, Alembic `0011`)  
**Existing Backend:** FastAPI `0.115.5` + SQLAlchemy `2.0.36` (`138` routes / `134` API endpoints across `15` router modules)  
**Frontend:** Next.js `15.5.29` + React `19.0.9` + TypeScript `5.7.2` (`axios` client in `frontend/src/lib/api.ts`)  
**Big Data & ML:** Kafka `3.8.1`, Apicurio Registry (`6` schemas), MinIO (Bronze/Silver/Gold), Spark `4.3.0` (`local[2]`), Scala `2.13` GraphX, LightGBM/XGBoost/Croston/SBA (`F0`–`F3`).  
**Parallel Django Stack Already Bootstrapped:** `backend_django/` (Django `5.1.4`, DRF `3.15.2`, GeoDjango, `redis:7.4-alpine`, `celery==5.4.0`) on port `8002`.
