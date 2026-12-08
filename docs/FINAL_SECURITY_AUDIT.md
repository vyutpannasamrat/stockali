# STOCKALI — Final Security Audit Report

## 1. Security Controls Verified
| Control | Implementation & Evidence | Status |
|---|---|---|
| **Authentication & Hashing** | `passlib` bcrypt + JWT (`HS256`, `iss=stockali-api`, `aud=stockali-client`, 60m expiry) | **PASS** |
| **Production Guards** | `app/main.py` enforces `_require_signing_key()`, forbids SQLite, forbids wildcard `*` CORS, disables `/docs` & `/redoc` in `production` | **PASS** |
| **RBAC & Pending Gate** | Self-registered `retailer` starts with `role="customer"`, `retailer_status="pending"` until Admin approval; `role="admin"` self-registration returns `403` | **PASS** |
| **Multi-Tenant Isolation** | `require_store_access()` on inventory, movements, pricing, pickups, verification docs, and store-specific products (`owner_store_id`) | **PASS** |
| **Private File Uploads** | `POST /retailer/verification/upload` & `/products/{id}/image`: extension allowlist, MIME check, 5 MB / 3 MB limits, UUID keys, private MinIO storage, `X-Content-Type-Options: nosniff` | **PASS** |
| **Rate Limiting** | Sliding-window rate limiter (`100 req / 60s` per IP+path) on `/api/v1/auth/*` and `/api/v1/signals/events` | **PASS** |
| **Concurrency Safety** | `SELECT ... FOR UPDATE` row locking on `StoreProduct` in pickup reservation, collection, cancellation, and auto-expiry (`B2B-N-13`) | **PASS** |
| **Audit Logging** | `AuditLog` records admin reviews, verification uploads, listing reports, and system auto-expiries | **PASS** |

## 2. Dependency Audit (`pnpm audit --prod --audit-level=high`)
- **Finding:** `4` vulnerabilities reported in transitive `postcss` (`<=8.5.17` via `next`): 2 high-severity `sourceMappingURL` build-time advisories (`GHSA-6g55-p6wh-862q`, `GHSA-r28c-9q8g-f849`).
- **Residual Risk:** **Low** (build-time CSS compilation only; untrusted CSS is never parsed at runtime). Upgrading `next` beyond `15.5.x` is tracked for post-capstone maintenance.

## 3. Residual Production Recommendations
- Replace `localStorage` JWT storage with `HttpOnly; Secure; SameSite=Lax` cookies before public commercial launch.
- Replace simulated `B2C-A-02` OTP (`demo_otp: "123456"`) with an authenticated SMTP/SMS provider behind env config.
