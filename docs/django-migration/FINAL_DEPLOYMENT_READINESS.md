# Final Deployment Readiness

- **Local / Development Compose (`docker-compose.yml`):** Validated (`docker compose config -q`), all `9` services running cleanly (`django_backend`, `celery_worker`, `db`, `redis`, `kafka`, `apicurio` healthy; `frontend`, `minio`, `spark` up).
- **Production Compose (`docker-compose.django.prod.yml`):** Validated (`config -q`), Caddy TLS reverse proxy (`80/443`), private `stockali_internal` bridge network, JSON log rotation, zero hardcoded secrets.
- **Django Production Readiness:** `python manage.py check --deploy` (`ENVIRONMENT=production`) → `0` issues; `collectstatic --noinput` → `171` static files collected; `core.0001_initial` migration baseline applied.
- **Backup & Restore:** `pg_dump -Fc` + isolated `pg_restore` verified with `FC: no differences encountered` across all `40` tables.
