# Phase 2 Security & RBAC Test Report

## Authentication & Token Compatibility
- Password hashing preserves `$sha256-bcrypt$` compatibility with existing PostgreSQL `users.hashed_password` records (`customer1`, `retailer1`, `admin1` verified).
- JWT tokens use `HS256` with `iss="stockali-api"` and `aud="stockali-client"`, matching FastAPI's contract.
- Unauthenticated requests to protected endpoints (`/api/v1/auth/me`, `/api/v1/retailer/stores`, `/api/v1/ds/*`) return `401 Unauthorized`.
- Invalid credentials on `/api/v1/auth/login` return `401 Unauthorized`.
- Duplicate username registration on `/api/v1/auth/register` returns `409`/`400`.

## Role-Based Access Control (RBAC) Verified in `pytest`
- `customer1` (`role=customer`):
  - Allowed (`200`): `/api/v1/customer/*`, `/api/v1/auth/me`.
  - Denied (`403`): `/api/v1/retailer/*`, `/api/v1/ds/*`, `/api/v1/analytics/admin/overview`, `/api/v1/admin/*`.
- `retailer1` (`role=retailer`):
  - Allowed (`200`): `/api/v1/retailer/*`, `/api/v1/inventory/*`, `/api/v1/ds/*`, `/api/v1/analytics/dashboard`, `/api/v1/graphs/*`.
  - Denied (`403`): `/api/v1/admin/*`, `/api/v1/analytics/admin/overview`.
- `admin1` (`role=admin`):
  - Allowed (`200`): `/api/v1/admin/*`, `/api/v1/analytics/admin/overview`.

## Input Validation Fix Applied in Phase 2
- `POST /api/v1/retailer/verification/documents` and `POST /api/v1/retailer/verification/upload` previously raised `KeyError` (`500`) on missing `store_id`; fixed to return `400 Bad Request`.
