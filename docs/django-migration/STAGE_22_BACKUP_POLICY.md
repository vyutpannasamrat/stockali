# STOCKALI — STAGE 22: BACKUP POLICY

**Date:** 2026-12-09  
**Databases & Storage:** PostgreSQL 16.9 + PostGIS 3.5 (`stockali_db`), MinIO (`stockali_minio`), ML Artifacts & `.env` Configuration

---

## 1. Recovery Objectives (RPO & RTO)

| Asset Tier | Target RPO | Target RTO | Backup Mechanism |
| :--- | :--- | :--- | :--- |
| PostgreSQL 16 + PostGIS 3.5 | 24 hours (daily automated dump; WAL archiving recommended for < 15 min) | 30 minutes | `pg_dump -Fc` custom-format backup |
| MinIO Object Storage (KYC docs, Parquet datasets) | 24 hours | 45 minutes | Bucket mirror / volume snapshot (`stockali_minio_data`) |
| ML Model Artifacts & Forecast Outputs | 24 hours | 30 minutes | PostgreSQL (`forecasts`, `model_experiments`) + MinIO model artifacts |
| Environment & Compose Config | Per commit | 15 minutes | Encrypted offline backup of `.env` + Git-tracked `docker-compose.yml` & `deploy/` |

---

## 2. PostgreSQL + PostGIS Backup Procedure

- Uses PostgreSQL custom format (`pg_dump -Fc`) to preserve PostGIS spatial types, indexes, constraints, JSONB fields, and sequences.
- Never store unencrypted `.env` secrets or database dumps in Git.

---

## 3. Isolated Verification Drill (Executed 2026-12-09)

- **Script:** `stage22_dr_drill.bat`
- **Action:** `pg_dump -Fc` from primary database -> `CREATE DATABASE stockali_stage22_dr_test` -> `pg_restore` -> row-count verification -> `DROP DATABASE stockali_stage22_dr_test`.
- **Verified Restored Row Counts:**
  - `stores`: `566`
  - `products`: `1122`
  - `store_products`: `25320`
- **Exit Code:** `0` (primary database untouched).
