# STOCKALI — Django App Boundaries & API Compatibility Strategy

- **`stockali_django/`:** Project configuration (`settings.py`, `urls.py`, `celery.py`, `wsgi.py`).
- **`core/` (initial unified domain module during parallel parity phase):**
  - `models.py`: All `40` PostgreSQL + PostGIS tables (`managed = False`).
  - `auth.py`: `$sha256-bcrypt$` + `HS256` JWT (`iss=stockali-api`, `aud=stockali-client`) + RBAC & `StoreStaff` permissions.
  - `admin.py`: Internal Django Admin (`/django-admin/`) with `hashed_password` excluded and read-only `AuditLog`.
  - `tasks.py`: Celery tasks (`expire_stale_pickups_task`, `generate_scheduled_notifications_task`).
  - `views.py`: DRF views preserving exact `/api/v1/...` URLs, HTTP methods, status codes, and JSON payloads.
- **Compatibility Strategy:** Keep `backend/` (FastAPI on port `8000`) and `backend_django/` (Django on port `8002`) running side-by-side until all 134 endpoints pass parity & E2E tests.
