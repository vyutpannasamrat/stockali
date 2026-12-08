# STOCKALI — Django Security Review & Validation

- **Password Hashing:** Preserves `$sha256-bcrypt$` pre-hashing (`backend_django/core/auth.py`) preventing bcrypt 72-byte truncation.
- **JWT & RBAC:** `StockaliJWTAuthentication` enforces `iss`, `aud`, `exp`, and `is_active`; `require_roles()` + `has_store_access()` enforce customer/retailer/staff/admin tenant boundaries (`401` unauthenticated, `403` cross-tenant).
- **Django Admin (`/django-admin/`):** Separate mount path avoiding conflict with Next.js `/admin`; `hashed_password` excluded in `UserAdmin`; `AuditLogAdmin` read-only.
- **Secrets:** Loaded via `.env` / environment variables; zero hardcoded credentials.
- **Validation:** `test_django_parity.py` verified `401` unauthenticated, `403` customer->retailer/admin, `403` retailer->admin, and `200` authorized access.
