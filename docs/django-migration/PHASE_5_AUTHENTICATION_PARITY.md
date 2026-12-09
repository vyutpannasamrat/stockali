# Phase 5 Authentication Parity Report

## Password & Credential Compatibility
- **Existing Accounts Preserved:** `$sha256-bcrypt$` pre-hashed bcrypt records (`customer1`, `retailer1`, `admin1`) and standard bcrypt hashes are verified identically in `core/auth.py` (`verify_password`) without resetting user passwords or invalidating existing accounts.
- **New Registrations:** `hash_password()` emits `$sha256-bcrypt$` hashes compatible with both FastAPI and Django.
- **Inactive Users:** `login_view` and `StockaliJWTAuthentication` both reject `is_active=False` users with `401 Unauthorized`.

## JWT Contract & Validation (`StockaliJWTAuthentication`)
- **Algorithm:** `HS256` (`settings.JWT_ALGORITHM`)
- **Issuer & Audience:** Enforces `iss="stockali-api"` and `aud="stockali-client"`.
- **Expiration:** `ACCESS_TOKEN_EXPIRE_MINUTES` (default `60`).
- **Negative Cases Verified (`test_phase5_jwt_security_and_no_password_leak`):**
  - Expired token → `401`
  - Tampered signature → `401`
  - Wrong `aud` / `iss` → `401`
  - Missing `Authorization` header on protected routes → `401`
  - `hashed_password` absent from `/api/v1/auth/me` → verified.
