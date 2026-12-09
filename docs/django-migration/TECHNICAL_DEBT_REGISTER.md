# STOCKALI — Technical Debt Register

| ID | Severity | Area | Description | Recommended Remediation |
| --- | --- | --- | --- | --- |
| TD-01 | `MEDIUM` | Auth/JWT | `python-jose 3.3.0` emits `datetime.utcnow()` warnings; `passlib 1.7.4` is unmaintained (`bcrypt` already used directly). | Replace `python-jose` with `PyJWT` (`HS256`) and remove `passlib`. |
| TD-02 | `MEDIUM` | Frontend Deps | `pnpm audit --prod` flags `4` transitive `next > postcss` advisories (`2 moderate`, `2 high`, `0 critical`). | Upgrade `next` when compatible `postcss >=8.5.23` release is validated. |
| TD-03 | `MEDIUM` | Registry | `stockali_apicurio` uses `apicurio-registry-mem` (ephemeral on restart). | Back Apicurio with PostgreSQL storage in production. |
| TD-04 | `LOW` | Frontend Lint | Missing `.eslintrc.json` causes `npm run lint` to prompt interactively. | Commit non-interactive `.eslintrc.json` (`next/core-web-vitals`). |
| TD-05 | `LOW` | Legacy Files | `backend/` retains ML/Big Data scripts (`app/ml`, `app/lakehouse`, `app/streaming`) + Alembic `0011` history on disk. | Keep ML/Big Data modules; optionally move shared ML modules under `backend_django/` later. |
