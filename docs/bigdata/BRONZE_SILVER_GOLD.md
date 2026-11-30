# Bronze, Silver & Gold Medallion Architecture

## 1. Layer Responsibilities
- **Bronze (`stockali-bronze`):** Raw, append-only Parquet landing zone for Kafka events and operational snapshots. Preserves `event_id`, `event_type`, `event_timestamp`, `store_id`, `product_id`, and raw payload fields.
- **Silver (`stockali-silver`):** Cleansed, deduplicated (`event_id` uniqueness), null-key checked, and type-cast analytical tables. Includes both Python Medallion outputs and Spark batch/streaming outputs (`spark/`, `spark-stream/events/`).
- **Gold (`stockali-gold`):** Consumption-ready analytical datasets:
  - Daily store-product sales & revenue summaries (`spark/daily_sales/`)
  - Signal-tier isolated ML feature tables (`spark/ml_features/F0/`, `F0_plus/`, `F1/`, `F2/`, `F3/`)
  - Non-synthetic M5 benchmark aggregates (`m5_benchmark/daily_store_category_sales/`, `is_synthetic=False`)
  - Scala GraphX vertex, edge, and community Parquet outputs (`graphx/{graph_type}/latest/`)

## 2. Isolation Guarantees
1. **Signal-tier isolation:** F0, F0+, F1, F2, and F3 feature tables are written to separate Gold prefixes and verified by `test_spark_ml_features_strict_tier_isolation`.
2. **Synthetic vs. real benchmark isolation:** M5 benchmark Gold Parquet enforces `is_synthetic == False` and `dataset_source == "kaggle_m5"`, verified by `test_spark_m5_non_synthetic_isolation`.
