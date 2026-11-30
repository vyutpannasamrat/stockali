# Data Quality & Reconciliation

## 1. Automated Data Quality Checks (`data_quality_checks`)
Every Spark and Medallion run records structured quality assertions in PostgreSQL `data_quality_checks`:
- **Null-key checks:** `null_key_count == 0` for `store_id`, `product_id`, and `event_id`.
- **Uniqueness checks:** `spark_duplicates == 0` on `event_id` in Silver batch and Structured Streaming layers.
- **Tier isolation checks:** Verifies zero cross-tier column leakage across `F0`, `F0_plus`, `F1`, `F2`, and `F3`.

## 2. Cross-System Reconciliation (`GET /api/v1/observability/spark/reconciliation`)
Implemented in `backend/app/lakehouse/reconciliation.py`:
- **Sales Reconciliation:** Compares PostgreSQL `sales` total units and revenue against Spark Gold `daily_sales` Parquet (`units_match == True`, `revenue_match == True`).
- **Events Reconciliation:** Compares Bronze/Silver event counts, duplicate counts, and null `event_id` counts.
- **Lineage (`data_lineage`):** Tracks `source_uri -> target_uri`, `layer_from -> layer_to`, and `record_count` for every run.
