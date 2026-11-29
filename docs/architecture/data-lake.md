# STOCKALI V3 — MinIO Medallion Data Lake

## Buckets (Versioning Enabled)
1. **`stockali-bronze`** — Immutable raw event payloads and raw operational snapshots.
   - Streamed events: `events/event_date=YYYY-MM-DD/event_type=<type>/batch_<run_id>.parquet`
   - Columns: `event_id`, `event_type`, `event_timestamp`, `event_date`, `ingestion_timestamp`, `store_id`, `product_id`, `event_source`, `schema_version`, `source_metadata`, `raw_payload`.
2. **`stockali-silver`** — Schema-validated, UTC-normalized, identifier-standardized, deduplicated Parquet tables.
   - `events/clean_events.parquet`
   - `sales/clean_sales.parquet`
3. **`stockali-gold`** — Idempotent analytical Parquet aggregates (overwritten per full Silver recomputation so reprocessing never double-counts):
   - `aggregates/daily_sales_by_store_product.parquet`
   - `aggregates/daily_inventory_changes_by_store_product.parquet`
   - `aggregates/daily_oos_searches.parquet`
   - `aggregates/daily_restock_requests.parquet`

## Data Source Separation
- Operational synthetic events & sales (`is_synthetic=True`) are stored in `stockali-bronze` / `stockali-silver` / `stockali-gold`.
- Kaggle M5 historical sales (`data/raw/m5`, `is_synthetic=False`) remain completely separate and are never mixed into operational event buckets.
