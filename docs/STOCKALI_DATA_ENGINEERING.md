# STOCKALI — Big Data Engineering & GraphX

## Streaming & Lakehouse (Phase 1)
- **Kafka KRaft (`apache/kafka:3.8.1`):** Topics `stockali.sales.events`, `stockali.inventory.events`, `stockali.customer.events`, `stockali.restock.events`, `stockali.pickup.events`, `stockali.events.dlq`.
- **Apicurio Registry (`2.6.2.Final`):** 6 JSON Schemas (`sales-event-v1`, `inventory-event-v1`, `customer-search-v1`, `oos-search-v1`, `restock-request-v1`, `pickup-request-v1`).
- **MinIO:** `stockali-bronze`, `stockali-silver`, `stockali-gold` buckets.

## Apache Spark 4.3.0 (Phase 2)
- **Batch Jobs (`spark/jobs/`):**
  - `batch_events.py`: Bronze → schema validation, UTC normalization, `event_id` dedup → Silver Parquet (`stockali-silver/spark/events/`).
  - `batch_analytics.py`: 7 idempotent Gold Parquet tables (`daily_sales_by_store_product`, `weekly_sales_by_store_product`, `daily_inventory_changes`, `daily_oos_searches`, `daily_restock_requests`, `product_demand_summary`, `store_demand_summary`).
  - `batch_m5.py`: Isolated Kaggle M5 `is_synthetic=False` benchmark (`stockali-gold/m5_benchmark/`).
  - `batch_ml_features.py`: Tier-isolated `F0`–`F3` Parquet feature datasets (`stockali-gold/spark/ml_features/`).
- **Structured Streaming (`streaming_events.py`):** 5 Kafka topics → 10-minute watermark + `dropDuplicates(["event_id"])` → isolated `spark-stream/` prefix with persistent `/opt/spark-checkpoints`.

## Apache Spark GraphX Scala 2.13 (Phase 3)
- **Compiled JAR:** `/opt/spark-jars/stockali-graphx_2.13-0.1.0.jar` (`spark-graphx_2.13:4.3.0`, Scala `2.13.18`, Java 21).
- **3 Graphs:** `product-association` (session co-occurrence), `store-product` (bipartite listings & stock), `customer-interest` (SHA-256 `sess_<12hex>` pseudonymous bipartite graph).
