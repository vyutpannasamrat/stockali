# Phase 5 Dependency Security Audit

## Python / Django Backend (`stockali_django_backend`)
- Core framework & security packages:
  - `Django 5.1.4`, `djangorestframework 3.15.2`, `django-cors-headers 4.6.0`, `django-redis 5.4.0`
  - `psycopg 3.2.3`, `gunicorn 23.0.0`, `cryptography 51.0.1`, `urllib3 2.8.0`, `bcrypt 4.0.1`
- **Advisory Notes (No Immediate Exploit in STOCKALI Configuration):**
  - `python-jose 3.3.0` (`ecdsa 0.19.2`): emits `datetime.utcnow()` deprecation warnings and `ecdsa` has side-channel advisories for ECDSA keys; STOCKALI strictly pins `algorithms=[settings.JWT_ALGORITHM]` (`HS256`), so ECDSA is never used. Recommend migrating to `PyJWT` in a future maintenance cycle.
  - `passlib 1.7.4`: unmaintained upstream; STOCKALI `core/auth.py` uses `bcrypt 4.0.1` directly rather than `passlib`.

## Frontend (`stockali_frontend`)
- `pnpm audit --prod` (runtime dependencies): **4 vulnerabilities** (`2 moderate`, `2 high`, `0 critical`), all transitive inside `next > postcss` (`<=8.5.22`, CSS `sourceMappingURL` build-time parsing).
- `pnpm audit` (including `devDependencies`): **19 vulnerabilities** (`1 low`, `12 moderate`, `3 high`, `3 critical`), with the `3 critical` findings in dev-only test tooling (`vitest <3.2.6`, `tinypool <=2.1.0`), not shipped in production builds.
- Upgrading `next`/`vitest` across major versions is deferred to avoid breaking React 19 / Next.js 15.5.29 compatibility during migration.
