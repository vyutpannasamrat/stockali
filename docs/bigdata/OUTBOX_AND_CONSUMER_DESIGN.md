# Transactional Outbox & Consumer Design

## 1. Why Transactional Outbox?
Writing to PostgreSQL and publishing to Kafka in two separate calls risks dual-write inconsistency (e.g., DB commits but Kafka fails, or Kafka publishes for a rolled-back DB transaction). STOCKALI uses the **Transactional Outbox** pattern (`outbox_events` table in `backend/app/models/observability.py`).

## 2. Outbox Lifecycle (`backend/app/streaming/outbox.py`)
1. **Atomic Enqueue:** Business handlers (sales, inventory adjustments, pickups, customer events, restock requests) call `enqueue_outbox_event(session, ...)` in the **same** SQLAlchemy transaction as the domain write.
2. **Relay (`flush_outbox`):** Queries `OutboxEvent` rows with `status IN ('pending', 'failed')` and `retry_count < 10`, ordered by `created_at ASC`.
3. **Validation & Publish:** Validates each `payload_json` against Apicurio Registry and publishes to Kafka with `enable.idempotence=True` and `acks="all"`.
4. **Status Update:** Marks `status="published"` on success; on failure, increments `retry_count` and records `last_error` for bounded retry recovery.

## 3. Consumer & Deduplication (`backend/app/streaming/pipeline.py`)
- `consume_and_persist_events()` reads from the 5 domain topics using a Kafka consumer group.
- **Deduplication:** Tracks seen `event_id` values against existing Bronze records; duplicates are dropped and counted in `PipelineRun.duplicates_dropped`.
- **Dead Letter Queue:** Schema or JSON parse errors are routed to `stockali.events.dlq` and logged in `dead_letter_events`.
