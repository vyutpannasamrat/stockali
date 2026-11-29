# STOCKALI V3 — Phase 1 Architecture: Event Streaming & Medallion Data Lake

## Overview
Phase 1 adds a real, profile-gated event-streaming and object-storage foundation on top of the preserved STOCKALI MVP (`29f3725`) without modifying core PostgreSQL/PostGIS, Leaflet maps, or RBAC.

```
[Next.js Frontend] ──► [FastAPI API] ──► [PostgreSQL 16 + PostGIS]
                                          ├── Domain tables (sales, store_products, customer_events, restock_requests)
                                          └── outbox_events (atomic transactional outbox)
                                                 │
                                                 ▼ (Apicurio JSON Schema validation)
                                          [Apache Kafka 3.8.1 KRaft]
                                            ├── stockali.sales.events
                                            ├── stockali.inventory.events
                                            ├── stockali.customer.events
                                            ├── stockali.restock.events
                                            ├── stockali.pickup.events
                                            └── stockali.events.dlq
                                                 │
                                                 ▼ (Manual-commit consumer + dedup)
                                          [MinIO S3 Medallion Lakehouse]
                                            ├── stockali-bronze (raw payloads, date/event_type partitioned Parquet)
                                            ├── stockali-silver (validated, UTC-normalized, deduplicated Parquet)
                                            └── stockali-gold (idempotent daily analytical Parquet aggregates)
```

## Pinned Component Versions & Resource Limits
Total Docker Engine budget: **3.718 GiB RAM**.

| Service | Image | Profile | Memory Limit | Port(s) |
|---|---|---|---|---|
| `db` | `postgis/postgis:16-3.5` | default (`core`) | — | `5432` |
| `backend` | `stockali-backend` (Python 3.12) | default (`core`) | — | `8000` |
| `frontend` | `stockali-frontend` (Node 24 / Next.js 15) | default (`core`) | — | `3000` |
| `minio` | `cgr.dev/chainguard/minio@sha256:379194...` | `lakehouse` | `384m` | `9000`, `9001` |
| `kafka` | `apache/kafka:3.8.1` (KRaft, `-Xmx384M`) | `streaming` | `640m` | `9092` |
| `apicurio` | `apicurio/apicurio-registry-mem:2.6.2.Final` (`-Xmx256m`) | `streaming` | `384m` | `8081:8080` |

## Reliability & Known Limitations
- **Transactional Outbox (`outbox_events`):** Business writes and outbox inserts commit atomically in PostgreSQL. If Kafka is unreachable, events remain `pending`/`failed` with `retry_count` and are published upon recovery via `flush_outbox()`.
- **Delivery Guarantee:** At-least-once publishing + idempotent consumer deduplication by `event_id`.
- **Map & PostGIS Protection:** Existing Leaflet map (`/map`) and PostGIS `Geography(POINT, 4326)` queries remain untouched. Future Phase 2+ Spark/Gold layers will feed aggregate area demand into the Geospatial Intelligence workspace without altering Phase 1.
