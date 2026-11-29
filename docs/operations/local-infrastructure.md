# STOCKALI V3 — Local Infrastructure & Operations Guide

## Docker Compose Profile Commands

1. **Start Core Services Only (MVP: PostgreSQL+PostGIS, FastAPI, Next.js):**
   ```bash
   docker compose up -d
   ```
2. **Start Apache Kafka (KRaft) & Apicurio Registry:**
   ```bash
   docker compose --profile streaming up -d
   ```
3. **Start MinIO Object Storage:**
   ```bash
   docker compose --profile lakehouse up -d
   ```
4. **Start All Phase 1 Services Together:**
   ```bash
   docker compose --profile lakehouse --profile streaming up -d
   ```
5. **Stop Optional V3 Infrastructure (keep Core running):**
   ```bash
   docker compose --profile lakehouse --profile streaming stop
   ```
6. **Check Health & Container Resource Usage:**
   ```bash
   docker compose ps
   docker stats --no-stream
   curl http://localhost:8000/api/v1/health
   curl http://localhost:8000/api/v1/observability/status
   ```

## Recovery & Replay
- **Kafka Outage Recovery:** Business endpoints commit to `outbox_events` atomically. Once Kafka is back, run:
  `POST /api/v1/observability/outbox/flush` (retailer/admin JWT required).
- **Medallion Reprocessing:** Run `POST /api/v1/observability/medallion/run` — Silver deduplicates by `event_id` and Gold overwrites aggregate Parquet files idempotently without double-counting.
