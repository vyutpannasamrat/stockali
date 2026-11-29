# STOCKALI Spark Structured Streaming

## Overview
`spark/jobs/streaming_events.py` implements continuous or triggered micro-batch stream processing from Apache Kafka (KRaft) to MinIO Silver and Gold layers.

## Stream Topology
- **Source:** Kafka topics `stockali.sales.events`, `stockali.inventory.events`, `stockali.customer.events`, `stockali.restock.events`, `stockali.pickup.events`.
- **Consumer Group:** `stockali-spark-streaming`.
- **Schema Parsing & Envelope Validation:** Parses JSON payloads into `EVENT_ENVELOPE_SCHEMA` and separates invalid/malformed records.
- **Watermarking & Deduplication:** Applies `.withWatermark("event_ts_utc", "10 minutes").dropDuplicates(["event_id"])` on valid events.
- **Sinks (`foreachBatch`):**
  - Valid Silver events -> `s3a://stockali-silver/spark-stream/events/` (partitioned by `event_date`).
  - Incremental Gold counts -> `s3a://stockali-gold/spark-stream/event_counts_by_type/`.
  - Malformed/rejected records -> `s3a://stockali-bronze/spark-stream/rejected_events/`.
- **Checkpointing & Recovery:** Persisted to Docker volume `spark_checkpoints` (`/opt/spark-checkpoints/valid_events` and `/opt/spark-checkpoints/rejected_events`) so restarts resume from committed Kafka offsets without reprocessing already-committed batches.
- **Modes:**
  - `--available-now`: Drains all available Kafka offsets and exits cleanly (used in verification and bounded runs).
  - Default (`processingTime="10 seconds"`, optional `--max-seconds N`): Continuous micro-batch streaming with SIGTERM/SIGINT graceful shutdown.
