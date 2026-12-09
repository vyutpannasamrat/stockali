# Phase 2 Unresolved Issues & Phase 3 Backlog

1. **50 Migrated Endpoints Not Yet Individually Covered in `pytest`:**
   - All 134 business/auth/health endpoints are implemented in Django views and pass `manage.py check`, with 85 endpoints directly exercised in `tests/test_django_parity.py`. The remaining 50 endpoints (primarily `POST`/`PUT`/`PATCH`/`DELETE` mutations, file uploads/downloads, and destructive admin actions) need dedicated `pytest` cases with isolated rollback/cleanup in Phase 3.
2. **48 Unmapped PostgreSQL Columns & 19 Nullability Diffs in `core/models.py`:**
   - Because `managed = False` is active, runtime queries work without altering `stockali_db`, but `core/models.py` must be aligned with `information_schema.columns` before any `managed = True` migration or Django ORM writes to those columns.
3. **KeyError Guarding on Optional/Missing Body Fields in Remaining Views:**
   - During Phase 2 testing, `POST /api/v1/retailer/verification/documents` and `/upload` were hardened to return `400` instead of `500` on missing `store_id`. Other `POST`/`PUT`/`PATCH` views using direct `request.data["key"]` indexing (e.g. `POST /api/v1/customer/shopping-lists` when `store_id` is omitted) should be audited in Phase 3 for uniform `400`/`422` validation errors.
4. **FastAPI Swagger/ReDoc UI (`/docs`, `/redoc`):**
   - `/openapi.json` is served by Django (`200`), while interactive `/docs` and `/redoc` remain FastAPI-only unless `drf-spectacular` is added in Phase 3 if desired.
5. **Frontend Cutover Deferred:**
   - Next.js (`:3000`) continues pointing to FastAPI (`:8000`) per Phase 2 constraints; cutover to Django (`:8002`) is scheduled for Phase 4 after Phase 3 dual-backend parity diffing.
