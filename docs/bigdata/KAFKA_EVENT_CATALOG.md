# STOCKALI Kafka Event Catalog

## 1. Broker Configuration
- **Engine:** Apache Kafka `3.8.1` in **KRaft mode** (no ZooKeeper container).
- **Topic topology:** 5 domain topics + 1 Dead Letter Queue (DLQ) topic, each configured with `num_partitions=3`, `replication_factor=1` (`app/streaming/pipeline.py`).

## 2. Topics
| Topic Name | Domain | Apicurio Artifact ID | Partition/Key |
|---|---|---|---|
| `stockali.sales.events` | Completed sales & checkout events | `sale-event-v1` | `store_id` / `event_id` |
| `stockali.inventory.events` | Stock adjustments, thresholds, batch updates | `inventory-event-v1` | `store_id` / `event_id` |
| `stockali.customer.events` | Views, searches, OOS searches, cart actions | `customer-event-v1` | `store_id` / `event_id` |
| `stockali.restock.events` | Customer "Notify Me" / restock requests | `restock-event-v1` | `store_id` / `event_id` |
| `stockali.pickup.events` | Pickup reservations, readiness, fulfillment | `pickup-event-v1` | `store_id` / `event_id` |
| `stockali.events.dlq` | Schema-invalid or malformed events | `dlq-event-v1` | Original topic + offset |

## 3. Canonical Event Envelope
Constructed by `build_event_envelope()` in `backend/app/streaming/outbox.py`:
- `event_id`: UUID v4 string (used for downstream deduplication)
- `event_type`: Domain action string
- `event_timestamp`: UTC ISO-8601 timestamp
- `store_id`: UUID string or `null`
- `product_id`: UUID string or `null`
- `event_source`: Producer service identifier (e.g. `stockali-api`)
- `schema_version`: Semantic version (`1.0.0`)
- `payload`: Event-specific JSON object
