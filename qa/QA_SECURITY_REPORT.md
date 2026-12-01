# STOCKALI — QA Security Report

Executed safe, non-destructive security & authorization verification against `http://localhost:8001` and `stockali_qa` via `backend/tests/test_qa_security_and_api.py`, `test_security_acceptance.py`, and Playwright `e2e_full_journey.spec.ts`.

## Tested Controls & Results
| Security Control | Test Method | Result |
|---|---|---|
| Invalid / tampered JWT | `Bearer invalid.jwt.token` on `/api/v1/retailer/stores` | **PASS** (`HTTP 401`) |
| Expired JWT | `exp = now - 5m` on `/api/v1/retailer/stores` | **PASS** (`HTTP 401`) |
| Privilege escalation on registration | `POST /api/v1/auth/register` with `role="admin"` | **PASS** (`HTTP 403`) |
| Pending retailer approval gate (`SEC-01`) | `role="retailer"` signup -> assigned `customer` + `pending` until Admin approval | **PASS** |
| Customer -> Retailer/Admin isolation | `team_customer_1` accessing `/api/v1/retailer/stores`, `/api/v1/admin/audit-logs` | **PASS** (`HTTP 403`) |
| Retailer-to-Retailer tenant isolation | `team_retailer_1` accessing `team_retailer_2` store `/api/v1/inventory/{store_id}` | **PASS** (`HTTP 403`) |
| Sensitive field exposure | `GET /api/v1/auth/me` JSON inspection | **PASS** (`hashed_password` omitted) |
| Input validation | `radius_km=999` on `/api/v1/stores` | **PASS** (`HTTP 422`) |
| Concurrent inventory locking (`FOR UPDATE`) | `test_security_concurrent_inventory_reservation_and_duplicate_submit` | **PASS** (`HTTP 409` on race) |

## Remaining Security Notes
- Browser SPA stores JWT in `localStorage` (convenient for decoupled SPA; `HttpOnly` cookies recommended for hardened public production).
- `B2C-A-02` OTP remains `[DEMONSTRATION]` (`demo_otp: "123456"`).
