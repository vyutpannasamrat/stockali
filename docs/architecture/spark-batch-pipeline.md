# STOCKALI Spark Batch Pipeline

## Batch Jobs (`spark/jobs/`)
1. **`batch_events.py` (`spark_batch_events`)**
   - Reads raw Bronze Parquet events from `s3a://stockali-bronze/events/`.
   - Validates canonical envelope fields (`event_id`, `event_type`, parseable UTC `event_timestamp`, non-null JSON `payload`, `schema_version >= 1`).
   - Routes invalid records to `s3a://stockali-bronze/spark/rejected_events/`.
   - Standardizes `store_id` and `product_id`, normalizes timestamps to UTC, deduplicates by `event_id`, and writes Silver Parquet partitioned by `event_date` to `s3a://stockali-silver/spark/events/`.

2. **`batch_analytics.py` (`spark_batch_analytics`)**
   - Reads operational `sales` and `inventory_snapshots` from PostgreSQL and clean Spark Silver events from MinIO.
   - Produces idempotent Gold Parquet datasets under `s3a://stockali-gold/spark/`:
     - `daily_sales_by_store_product/`
     - `weekly_sales_by_store_product/`
     - `daily_inventory_changes/`
     - `daily_oos_searches/`
     - `daily_restock_requests/`
     - `product_demand_summary/`
     - `store_demand_summary/`
   - Preserves `is_synthetic` and keeps observed sales strictly separate from unmet demand signals (`oos_searches`, `restock_requests`, `unavailable_pickups`).

3. **`batch_m5.py` (`spark_batch_m5_benchmark`)**
   - Reads `/data/raw/m5/sales_train_validation.csv` and `calendar.csv`.
   - Unpivots daily columns into long format, tags every row `is_synthetic=False`, `dataset_source=kaggle_m5`, and writes `s3a://stockali-gold/m5_benchmark/daily_store_category_sales/` and `series_summary/`.

4. **`batch_ml_features.py` (`spark_batch_ml_features`)**
   - Computes leakage-free Window lag/rolling features (`rowsBetween(-N, -1)`) for `F0`, `F0+`, `F1`, `F2`, and `F3`.
   - Writes tier-isolated Parquet datasets to `s3a://stockali-gold/spark/ml_features/{F0,F0_plus,F1,F2,F3}/`.

All jobs record `PipelineRun`, `DataQualityCheck`, and `DataLineage` rows in PostgreSQL.
