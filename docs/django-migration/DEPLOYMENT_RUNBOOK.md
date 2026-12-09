# STOCKALI — Production Deployment Runbook

## Pre-Flight Checks
1. Confirm `.env.production` exists, `ENVIRONMENT=production`, `DEBUG` is unset/false, and `SECRET_KEY` is >= 50 random characters.
2. Take a pre-deploy database backup:
   ```sh
   docker compose -f docker-compose.django.prod.yml exec -T db pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc > backups/pre_deploy_$(date +%F_%H%M).dump
   ```

## Rollout
1. `docker compose -f docker-compose.django.prod.yml --env-file .env.production pull`
2. `docker compose -f docker-compose.django.prod.yml --env-file .env.production up -d --build`
3. `docker compose -f docker-compose.django.prod.yml exec django_backend python manage.py migrate --noinput`
4. `docker compose -f docker-compose.django.prod.yml exec django_backend python manage.py collectstatic --noinput`

## Health Verification
- `docker compose -f docker-compose.django.prod.yml ps` (all services `healthy`)
- `curl -sf https://$APP_DOMAIN/api/v1/health` (HTTP `200`, `database.connected=true`, `redis.connected=true`)
- `docker compose -f docker-compose.django.prod.yml exec celery_worker celery -A stockali_django inspect ping` (`pong`)

## Rollback
1. Roll back application image/commit and re-run `up -d`.
2. If a schema migration caused regressions, restore `backups/pre_deploy_*.dump` via `pg_restore` or run `python manage.py migrate core <previous_rev>`.
