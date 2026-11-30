# STOCKALI Big Data Architecture

## 1. Architectural Overview
STOCKALI combines an **operational OLTP core** (PostgreSQL 16 + PostGIS 3 + FastAPI) with an **event-driven analytical & graph intelligence plane** running inside Docker Compose on a single host (`~2.02 GiB` total across 7 containers within a `3.718 GiB` memory budget).

```
PostgreSQL 16 (OLTP + Outbox)
   │  atomic business write + outbox_events
   ▼
Outbox Relay (app/streaming/outbox.py)
   │  JSON Schema validation via Apicurio Registry 2.6.2.Final
   ▼
Apache Kafka 3.8.1 (KRaft, 5 domain topics + 1 DLQ topic)
   ├──► Python Consumer + Medallion Job (app/streaming/pipeline.py)
   ├──► Spark 4.3.0 Structured Streaming (spark/jobs/streaming_events.py)
   └──► MinIO S3A Data Lake (stockali-bronze / stockali-silver / stockali-gold)
            ├──► Spark 4.3.0 Batch Analytics & ML Features (local[2])
            └──► Scala 2.13.18 GraphX (3 networks -> Gold Parquet)
                     └──► FastAPI Graph & Observability APIs -> Next.js 15 UI
```

## 2. Explicit Scope & Honesty Boundaries
- **Spark execution mode:** Single-node `local[2]` inside `stockali_spark` (Eclipse Temurin 21 JRE + Spark 4.3.0 + Scala 2.13.18). It is **not** a multi-node Spark cluster or Kubernetes deployment.
- **OLTP isolation:** Analytical jobs (Spark, GraphX, Python Medallion) **never** write to or overwrite operational PostgreSQL inventory (`store_inventory`), prices, or pickups. They write analytical Parquet datasets to MinIO and audit metadata to `pipeline_runs`, `data_quality_checks`, and `data_lineage`.
- **Delivery semantics:** Outbox + idempotent Kafka producer (`enable.idempotence=True`, `acks="all"`) + `event_id` deduplication in Bronze/Silver provide **at-least-once delivery with idempotent/deduplicated downstream sinks** — not universal end-to-end exactly-once across external systems.
