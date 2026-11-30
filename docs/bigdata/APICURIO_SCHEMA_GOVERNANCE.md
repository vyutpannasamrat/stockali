# Apicurio Schema Governance

## 1. Registry Deployment
- **Service:** `stockali_apicurio` (`Apicurio Registry 2.6.2.Final`, in-memory/REST v2 API at `http://apicurio:8080/apis/registry/v2`).
- **Artifacts:** 6 JSON Schema artifacts registered via `register_schemas()` in `backend/app/streaming/registry.py`:
  1. `sale-event-v1`
  2. `inventory-event-v1`
  3. `customer-event-v1`
  4. `restock-event-v1`
  5. `pickup-event-v1`
  6. `dlq-event-v1`

## 2. Producer & Consumer Validation
- **Pre-publish validation:** `flush_outbox()` and `publish_events(..., validate_before_send=True)` validate every envelope against the Apicurio-registered JSON Schema via `validate_against_registry(artifact_id, envelope)` before sending to Kafka.
- **Consumer-side validation & DLQ routing:** `consume_and_persist_events()` validates incoming Kafka messages against the mapped Apicurio artifact. Invalid payloads are **never** written to Bronze/Silver; instead, they are routed to `stockali.events.dlq` and persisted in PostgreSQL `dead_letter_events` with `error_reason` and `raw_payload`.

## 3. Verification
- Verified in `backend/tests/test_streaming_lakehouse.py`: confirms all 6 schemas are registered and intentionally malformed events are rejected and routed to DLQ.
