# STOCKALI — Operational Playbook

## 1. Support & Governance Workflows
- Customer/retailer issues submitted via `POST /api/v1/customer/reports` or `/admin/support-requests` and resolved by admins in `/admin` or `/admin/workspace` with mandatory `AuditLog` entries.
- Store verification & suspension managed via `/admin/verifications/{id}/review`.

## 2. Service-Level Objectives (SLOs)
- **API Availability:** >= 99.5% (`GET /api/v1/health` HTTP `200`).
- **API Latency (Warm):** p95 < 250ms for catalog, store discovery, and pickup operations.
- **Pickup Expiry SLA:** Celery Beat runs `expire_stale_pickups_task` every 15 minutes to release uncollected stock holds.

## 3. Data Governance, Privacy & DR Drills
- **PII Protection:** Customer anonymization (`DELETE /api/v1/customer/account`), private MinIO verification buckets, zero `hashed_password` exposure.
- **Backups & DR:** Daily `pg_dump -Fc` to `./backups` + monthly isolated `pg_restore` checksum verification (`DISASTER_RECOVERY_PLAN.md`).
- **Security Monitoring:** Weekly `manage.py check --deploy`, dependency audits (`pnpm audit --prod`), and `AuditLog` anomaly review.
