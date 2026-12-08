# STOCKALI — Database Rollback Plan

1. **Zero Destructive Schema Changes:** All 40 Django models use `managed = False`; `stockali_db` remains owned by Alembic `0011`.
2. **Pre-Cutover Snapshot:** `docker compose exec -T db pg_dump -U stockali -Fc stockali > backups/pre_django_cutover.dump`
3. **Instant Rollback:** Keep `backend` (FastAPI on port `8000`) running in parallel; revert frontend `NEXT_PUBLIC_API_URL` / reverse proxy to `http://backend:8000` if any regression appears.
