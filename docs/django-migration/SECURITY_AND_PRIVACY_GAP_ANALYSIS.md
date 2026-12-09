# STOCKALI — Security and Privacy Gap Analysis

## Verified Security Posture
- `manage.py check --deploy` (`ENVIRONMENT=production`): `0` issues.
- `$sha256-bcrypt$` + `HS256` JWT (`iss`/`aud`/expiry enforced), `has_store_access` store isolation (including `store_forecasts_view`), private MinIO verification buckets, path traversal (`404`), `.exe` upload block (`400`), PII anonymization (`DELETE /api/v1/customer/account`), and `AuditLog` persistence all verified.

## Remaining Security & Privacy Gaps
1. **[MEDIUM] `next > postcss` Advisories (`4` runtime advisories in `pnpm audit --prod`):** Upgrade `next` when safe patch aligns with React 19.
2. **[MEDIUM] `python-jose` / `passlib` Replacement:** Migrate JWT encode/decode to `PyJWT` to eliminate `utcnow()` deprecations and unmaintained transitive `ecdsa`.
3. **[LOW] Per-Endpoint Auth Brute-Force Throttle:** Current DRF global throttle (`300/min` anon) should be tightened specifically on `/api/v1/auth/login` (`10/min` scoped throttle) before public internet exposure.
4. **[LOW] Log Redaction Policy:** Ensure structured stdout logs never log `Authorization` headers or request bodies containing passwords/OTPs.
