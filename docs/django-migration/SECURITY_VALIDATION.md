# STOCKALI — Security Validation Evidence

- `docker compose exec django_backend pytest -v` (`test_django_auth_rbac_and_all_migrated_domains`):
  - `GET /api/v1/retailer/stores` (no token) -> `401`
  - `GET /api/v1/retailer/stores` (`customer1`) -> `403`
  - `GET /api/v1/admin/audit-logs` (`customer1`, `retailer1`) -> `403`
  - `GET /api/v1/admin/audit-logs` (`admin1`) -> `200`
  - `GET /django-admin/` (unauthenticated) -> `302` redirect to Django Admin login
- FastAPI baseline security suite (`test_security_acceptance.py` 5/5, `test_qa_security_and_api.py` 1/1) remains passing on `:8000`.
