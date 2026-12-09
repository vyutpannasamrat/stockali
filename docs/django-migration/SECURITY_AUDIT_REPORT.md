# STOCKALI — Independent Security Audit Report

**Severity Summary:** `0 CRITICAL` | `0 HIGH` | `2 MEDIUM` | `1 LOW`

## Verified Controls
- **Authentication & Password Hashing:** `$sha256-bcrypt$` + `HS256` JWT (`iss="stockali-api"`, `aud="stockali-client"`); inactive users, expired/tampered/wrong-audience tokens rejected (`401`). `hashed_password` excluded from `/auth/me` and Django Admin.
- **RBAC & Object/Store Ownership:** Enforced via `require_roles(...)`, `user_id=request.user.id`, and `has_store_access(request.user, store_id)` (including `store_forecasts_view` IDOR remediation).
- **Upload & Path Security:** Verification docs (`<=5 MB`, strict ext/MIME whitelist) and images (`<=3 MB`) stored in private MinIO buckets; `../` path traversal returns `404`.
- **Django Deploy Check:** `python manage.py check --deploy` (`ENVIRONMENT=production`) → **`0` issues**.
- **DRF Rate Limiting:** `AnonRateThrottle` (`300/min`) and `UserRateThrottle` (`1000/min`) active.

## Findings
1. **[MEDIUM] `next > postcss` Runtime Advisories (`pnpm audit --prod`):** `4` transitive advisories (`2 moderate`, `2 high`, `0 critical`) in Next.js build-time CSS `sourceMappingURL` parsing. Mitigated by Next.js 15.5.29 build isolation; upgrade when Next.js bumps `postcss >=8.5.23`.
2. **[MEDIUM] `python-jose 3.3.0` / `passlib 1.7.4` Maintenance:** `python-jose` emits `datetime.utcnow()` warnings (`HS256` pinned, ECDSA unused); `passlib` is unused (`bcrypt` used directly). Recommend migrating `python-jose` to `PyJWT` post-capstone.
3. **[LOW] Development `CORS_ALLOWED_ORIGINS` Auto-Append:** `DEBUG=True` auto-allows `localhost:3001/3002`; production (`ENVIRONMENT=production`) requires explicit `CORS_ORIGINS`.
