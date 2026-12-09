# STOCKALI — STAGE 22: INCIDENT RESPONSE RUNBOOK

**Date:** 2026-12-09  
**Scope:** STOCKALI Production Operations (Django, Next.js, PostgreSQL/PostGIS, Redis, Celery, Kafka, MinIO, Spark)

---

## 1. Incident Severity Definitions

| Severity | Definition | Target Response | Examples |
| :--- | :--- | :--- | :--- |
| **SEV-1 (Critical)** | Complete platform outage, data loss risk, or auth/security breach | Immediate (< 15 min) | `StockaliDjangoDown`, `StockaliDatabaseDown`, data corruption |
| **SEV-2 (High)** | Major workflow degraded or dependency down (`Redis`, `MinIO`, checkout/pickup failing) | < 30 min | `StockaliRedisDown`, `StockaliMinIODown`, `StockaliElevated5xxRate` |
| **SEV-3 (Medium)** | Non-critical pipeline failure, elevated DLQ, or single-tenant UI issue | < 4 hours | `stockali_dlq_events_total` growth, Spark batch failure |
| **SEV-4 (Low)** | Minor cosmetic bug, non-urgent warning, documentation drift | Next business day | Deprecation warnings, non-blocking UI polish |

---

## 2. Triage & Diagnostic Commands

1. **Check container health:**
   ```powershell
   cmd /c docker compose ps
   ```
2. **Check live `/api/v1/health` and `/metrics`:**
   ```powershell
   cmd /c curl -s -i http://localhost:8000/api/v1/health
   cmd /c curl -s http://localhost:8000/metrics
   ```
3. **Trace a failing request by `X-Request-ID`:**
   ```powershell
   cmd /c docker compose logs django_backend --tail=200
   ```
4. **Inspect Celery, PostgreSQL, Redis, MinIO, Kafka:**
   ```powershell
   cmd /c docker compose logs celery_worker --tail=100
   cmd /c docker compose logs db --tail=100
   ```

---

## 3. Escalation & RCA Template

Every SEV-1 and SEV-2 incident requires a post-incident Root Cause Analysis (RCA) recording:
- **Incident ID & Severity**
- **Timeline (Detection -> Mitigation -> Resolution)**
- **Correlated `X-Request-ID` / Metric Spikes**
- **Root Cause & Contributing Factors**
- **Immediate Remediation & Permanent Preventative Actions**
