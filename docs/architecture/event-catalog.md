# STOCKALI V3 — Event Catalog & Apicurio Schemas

All schemas are registered in **Apicurio Registry** (`groupId=stockali`, `type=JSON`, compatibility=`BACKWARD`).

## Canonical Event Envelope
Every event conforms to:
- `event_id` (string, UUID)
- `event_type` (string)
- `event_timestamp` (string, UTC ISO-8601)
- `store_id` (string | null)
- `product_id` (string | null)
- `event_source` (string, e.g. `stockali-api`)
- `schema_version` (string, e.g. `1.0.0`)
- `payload` (object)

## Topics & Registered Schemas

| Kafka Topic | Apicurio Artifact ID | `event_type` | Triggering Endpoint |
|---|---|---|---|
| `stockali.sales.events` | `sales-event-v1` | `sale.recorded` | `POST /api/v1/sales` |
| `stockali.inventory.events` | `inventory-event-v1` | `inventory.updated` | `PUT /api/v1/inventory/{store_id}/{product_id}` |
| `stockali.customer.events` | `customer-search-v1` | `customer.search`, `customer.view` | `POST /api/v1/signals/events` (`event_type=search` or `view`; `GET /products` is strictly read-only) |
| `stockali.customer.events` | `oos-search-v1` | `customer.oos_search` | `POST /api/v1/signals/events` (`event_type=oos_search`) |
| `stockali.restock.events` | `restock-request-v1` | `restock.requested` | `POST /api/v1/signals/restock-requests` |
| `stockali.pickup.events` | `pickup-request-v1` | `pickup.unavailable` | `POST /api/v1/signals/events` (`event_type=unavailable_pickup`; full pickup-order CRUD is not in MVP) |
| `stockali.events.dlq` | — | Invalid / malformed events | Routed by Kafka consumer on schema/JSON failure |
