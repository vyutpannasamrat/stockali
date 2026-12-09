# STOCKALI — STAGE 22: LOGGING STRATEGY

**Date:** 2026-12-09  
**Middleware:** `core.observability.RequestObservabilityMiddleware` (`c:\Projects\stockali\backend_django\core\observability.py`)

---

## 1. Correlation IDs (`X-Request-ID`)

- Every incoming HTTP request to Django is assigned a correlation ID via `X-Request-ID`:
  - If the client supplies `X-Request-ID`, it is preserved (sanitized/bounded).
  - Otherwise, a 16-character hex correlation ID is generated per request.
- `X-Request-ID` is echoed on every HTTP response header for end-to-end tracing between Next.js (`:3000`), Gunicorn/Django (`:8000`), and Celery workers.

---

## 2. Structured Log Format

Django request logs emit structured key-value lines:

```text
req_id=<id> method=<HTTP_METHOD> path=<NORMALIZED_PATH> status=<STATUS_CODE> duration_ms=<MS>
```

Example observed header on `GET /api/v1/health`:
- `X-Request-ID: 43b147cc71c045fc`

---

## 3. Sensitive Data & PII Redaction Policy

- **Never logged:**
  - Raw passwords or password hashes
  - JWT access/refresh tokens (`Authorization: Bearer ...` headers)
  - Database, Redis, Kafka, or MinIO credentials
  - Customer/retailer PII payloads (emails, phone numbers, addresses, uploaded KYC document bytes)
- Path and query parameters are not dumped with sensitive tokens; request bodies are excluded from access logs.

---

## 4. Service Log Aggregation

All 9 Docker Compose services (`stockali_django_backend`, `stockali_celery_worker`, `stockali_db`, `stockali_redis`, `stockali_kafka`, `stockali_apicurio`, `stockali_frontend`, `stockali_minio`, `stockali_spark`) write stdout/stderr to Docker's JSON logging driver, accessible uniformly via `docker compose logs <service>`.
