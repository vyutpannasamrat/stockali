# STOCKALI — FastAPI to Django Migration Progress

**Last Updated:** 2026-12-09  
**Status:** **FINAL TRANSFORMATION COMPLETE** (Django `:8000` Sole Active Backend)  
**Primary Branch:** `main`  

- **Backend:** Django 5.1.4 + DRF 3.15.2 on port `8000` (`24/24` pytest, `check --deploy` `0` issues).
- **Frontend:** Next.js 15.5.29 on port `3000` (`tsc` `0` errors, `16/16` Vitest, `5/5` Playwright E2E, `3/3` Playwright `a11y`).
- **Database:** PostgreSQL 16.9 + PostGIS 3.5.2, `40` `managed=True` models, `core.0001_initial`, `FC: no differences encountered`.
- **FastAPI Retirement:** `stockali_backend` removed, `backend/app/main.py`, `backend/app/api/`, `backend/Dockerfile*` removed, `0` active FastAPI/Uvicorn references.
