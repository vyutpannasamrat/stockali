# Phase 3 Backup & Restore Test Report

## Backup Execution
- **Tool:** `pg_dump -U stockali -d stockali -Fc` (PostgreSQL custom compressed archive)
- **Backup Artifact:** `stockali_pre_phase3.dump` (captured prior to Phase 3 model/migration changes)
- **Pre-Backup Checksums:** `pre_phase3_checksums.json` (`40 / 40` tables)

## Isolated Restore Test
1. Created isolated database `stockali_phase3_clone` inside `stockali_db`.
2. Restored `stockali_pre_phase3.dump` via `pg_restore -U stockali -d stockali_phase3_clone --no-owner --no-acl` (exit code `0`).
3. Executed `record_checksums.py` against `stockali_phase3_clone` and compared against `pre_phase3_checksums.json` using `fc`:
   - Result: **`FC: no differences encountered`** (100% row count and PK MD5 match across all 40 tables).
4. Cleaned up temporary clone database `stockali_phase3_clone` after verification.
