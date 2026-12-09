# Phase 7 Deployment & Operations Runbook

## 1. Local Development Startup (Parallel FastAPI + Django)
```sh
docker compose --profile lakehouse --profile streaming --profile spark up -d
docker compose exec django_backend python manage.py migrate --fake-initial
```

## 2. Django-Only Production Deployment
1. Populate `.env.production` from `.env.production.example` (never commit `.env.production`).
2. Build and start the private-network Caddy stack:
   ```sh
   docker compose -f docker-compose.django.prod.yml --env-file .env.production up -d --build
   ```
3. Run Django migrations and static collection:
   ```sh
   docker compose -f docker-compose.django.prod.yml exec django_backend python manage.py migrate --noinput
   docker compose -f docker-compose.django.prod.yml exec django_backend python manage.py collectstatic --noinput
   docker compose -f docker-compose.django.prod.yml exec django_backend python manage.py check --deploy
   ```

## 3. Database Backup & Restore
- **Backup:** `docker compose exec -T db pg_dump -U stockali -d stockali -Fc > stockali_backup_$(date +%F).dump`
- **Restore (to target DB):** `pg_restore -U stockali -d <target_db> --clean --if-exists --no-owner --no-acl stockali_backup.dump`

## 4. Rollback Procedure
- **Frontend Rollback:** Set `NEXT_PUBLIC_API_URL=http://localhost:8000` in `.env` and restart `frontend`.
- **Migration Rollback:** `docker compose exec django_backend python manage.py migrate core <target_rev>` (or `--fake` for metadata-only rollback).
