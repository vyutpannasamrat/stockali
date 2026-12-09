# Phase 8 Rollback Report

## Rollback Verification & Procedure
Although FastAPI is retired from the active runtime, emergency rollback remains possible without data loss:
1. **Database:** All `40` application tables preserve identical row counts and PK checksums (`FC: no differences encountered` between `pre_phase3_checksums.json` and `final_phase8_checksums.json`), and `alembic_version` (`0011`) remains intact. Backup `stockali_pre_phase3.dump` is stored in session artifacts.
2. **Code Rollback:** `git revert` on the Phase 8 commit (once committed) restores the `backend` service in `docker-compose.yml` and `http://localhost:8000` in `frontend/`.
3. **Migration Rollback:** `docker compose exec django_backend python manage.py migrate core zero --fake` unregisters Django's baseline without modifying tables.
