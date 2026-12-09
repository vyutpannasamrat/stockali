# Phase 6 Kafka & Event Streaming Validation

## Live Kafka Cluster (`stockali_kafka`, `apache/kafka:3.8.1`, port `9092`)
- **Verified Topics (`kafka-topics.sh --list`):**
  1. `stockali.customer.events`
  2. `stockali.inventory.events`
  3. `stockali.pickup.events`
  4. `stockali.restock.events`
  5. `stockali.sales.events`
  6. `stockali.events.dlq`
  7. `__consumer_offsets`

## Apicurio Schema Registry (`stockali_apicurio`, port `8081`)
- `GET http://localhost:8081/apis/registry/v2/groups/default/artifacts` → HTTP `200` (`{"artifacts":[],"count":0}`; uses `apicurio-registry-mem:2.6.2.Final` in-memory store).

## Transactional Outbox & Dead-Letter Queue (`PostgreSQL`)
- `OutboxEvent` records: `704` `published`, `20` `failed`, `1` `pending`.
- `DeadLetterEvent` records: `68` persisted DLQ events.
- `POST /api/v1/observability/outbox/flush` verified in Django (`core/views_intel_extra.py`).
