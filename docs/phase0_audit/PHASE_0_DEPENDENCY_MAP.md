# PHASE 0 — Implementation Dependency Map

| Workstream | Req IDs | Affected Files | DB / API Dependencies | Parallelizable? | Priority |
|---|---|---|---|---|---|
| **WS-001** Outbox enum fix | `SHR-C-08` | `backend/app/api/v1/retailer.py` | Apicurio `pickup-request-v1` | Independent | P0 |
| **WS-002** Security test cleanup | `QA`, `V3-P3` | `backend/tests/test_security_acceptance.py` | PostgreSQL `stores` | Independent | P0 |
| **WS-003** Alternate-name & rate-limit tests | `B2C-B-05`, `SHR-C-10` | `backend/tests/test_v3_complete_platform.py`, `test_security_acceptance.py` | FastAPI `/products`, middleware | Independent | P1 |
| **WS-004** Playwright E2E suite | `1.A`–`4.A` | `frontend/tests/` (new E2E specs) | Running `stockali_frontend` + `stockali_backend` | After WS-001/002 | P1 |
| **WS-005** Normalized unit price & area trends | `B2C-E-04`, `B2C-J-01` | `backend/app/api/v1/products.py`, `customer.py` | `Product`, `CustomerEvent` | Independent | P2 |
| **WS-006** Migration `0007` operational fields | `B2B-D-11/12`, `B2B-E-05/06`, `B2B-I-07/08` | `alembic/versions/0007_*.py`, `inventory.py`, `platform_v3.py`, `retailer.py` | `0006` head | Sequential (`0007` first) | P2 |
| **WS-007** Lightweight scheduler | `BD-C-08`, `SHR-C-11` | `backend/app/main.py` or `spark/jobs/` | `batch_analytics.py` | After WS-001 | P2 |
