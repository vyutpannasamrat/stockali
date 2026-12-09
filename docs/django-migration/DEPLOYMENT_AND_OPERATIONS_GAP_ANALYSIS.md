# STOCKALI — Deployment and Operations Gap Analysis

## Verified Infrastructure
- `docker-compose.yml` (`9/9` services running, Django `:8000`) and `docker-compose.django.prod.yml` (`caddy` + `frontend` + `django_backend` + `celery_worker` + `celery_beat` + `db` + `redis`) validated (`config -q` exit `0`).
- `.github/workflows/stockali-ci.yml` configured; `DISASTER_RECOVERY_PLAN.md` and `pg_dump`/`pg_restore` verified.

## Operational Gaps
1. **[HIGH for Public Launch / MEDIUM Locally] External Host, Domain & Secrets:** VPS provisioning, DNS records for Caddy TLS, and `.env.production` secrets are not yet provisioned.
2. **[MEDIUM] Observability & Error Tracking Exporters:** Prometheus/Grafana/Sentry endpoints are not yet wired to `django_backend` and `celery_worker` containers (monitoring currently relies on `/api/v1/health`, `/api/v1/observability/status`, and Docker JSON logs).
3. **[MEDIUM] Persistent Apicurio Registry:** Switch from `apicurio-registry-mem` to PostgreSQL-backed Apicurio persistence.
4. **[LOW] Automated Cron Backup Container:** Schedule `pg_dump -Fc` cron job on the host/container and ship to off-host object storage.
