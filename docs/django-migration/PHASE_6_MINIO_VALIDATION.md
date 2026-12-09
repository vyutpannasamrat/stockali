# Phase 6 MinIO & Object Storage Validation

## Live MinIO (`stockali_minio`, ports `9000` S3 API / `9001` Console)
Verified via boto3 S3v4 client (`core.views_intel._s3_client`) in `test_phase6_minio_and_graphx_parquet_artifacts`:

| Bucket | Sampled Objects Count | Contents Verified |
| --- | --- | --- |
| `stockali-bronze` | `142` | Raw Kafka/event parquet batches (`events/event_date=.../*.parquet`) |
| `stockali-silver` | `9` | Cleaned Spark streaming & batch parquet (`events/clean_events.parquet`, `sales/clean_sales.parquet`, `spark-stream/events/...`) |
| `stockali-gold` | `175` | Aggregates (`daily_sales_by_store_product.parquet`, `daily_oos_searches.parquet`, etc.) & GraphX parquet outputs |

## Private Document & Image Storage
- Store verification documents (`verifications/{store_id}/{doc_id}{ext}`) and product images (`product_images/{product_id}/{uuid}{ext}`) are stored with private S3 permissions and served through authenticated/authorized Django proxy views (`X-Content-Type-Options: nosniff`).
