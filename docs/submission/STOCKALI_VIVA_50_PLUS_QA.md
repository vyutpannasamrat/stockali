# STOCKALI — 52 Technical Viva Questions & Answers

## A. PostgreSQL & PostGIS (Q1–Q5)
1. **Why use PostGIS `GEOGRAPHY(POINT, 4326)` instead of `GEOMETRY`?**
   - *Answer:* `GEOGRAPHY` computes distances in meters on the WGS84 spheroid (`ST_DWithin` takes meters directly), avoiding flat-plane degree distortion across Indian latitudes (`8°N` to `28°N`).
   - *Follow-up:* Why `GiST` index (`ix_stores_location_gist`)? B-tree cannot index 2D spatial bounding boxes; GiST enables fast spatial pruning before exact spheroidal `ST_Distance`.
2. **Why did migration `0009` drop `uq_sales_store_prod_date`?**
   - *Answer:* A unique constraint on `(store_id, product_id, sale_date)` blocked multiple legitimate POS or pickup-completion sales of the same SKU on the same day. Dropping it and aggregating intra-day sales in `load_panel_dataframe()` preserves POS fidelity and ML daily-panel alignment.
3. **How do you prevent N+1 queries in GeoJSON store discovery?**
   - *Answer:* `/api/v1/stores/geojson` runs a batched aggregation query for stock/risk counts across matched `store_id`s rather than querying per store.
4. **How is the Indian geography hierarchy structured?**
   - *Answer:* `india_states` → `india_districts` → `india_cities` → `india_localities` (PostGIS centroid) → `stores.locality_id`, linked with deterministic UUIDv5 (`det_uuid()`).
5. **How do you test fresh migrations without risking production/demo data?**
   - *Answer:* Create an isolated temporary database (`stockali_mig_test`), enable `postgis`, run `alembic upgrade head` (`0001` → `0010`), verify `alembic current`, and drop `stockali_mig_test`.

## B. Transactions & Concurrency (Q6–Q9)
6. **How does STOCKALI prevent overselling under concurrent pickup/sale requests?**
   - *Answer:* `record_sale()` and `update_pickup_status()` acquire row-level pessimistic locks (`SELECT ... FOR UPDATE` via `.with_for_update()`) on `StoreProduct` and validate `sellable = current_stock - reserved_stock >= qty` inside the transaction.
   - *Follow-up:* What happens if two requests race for the last 1 unit? The first commits and increments `reserved_stock` (or decrements `current_stock`); the second reads the updated row after lock release and fails with `HTTP 409 Conflict`.
7. **How is double-reservation or double-release prevented in the pickup lifecycle?**
   - *Answer:* `PickupRequest` tracks `stock_reserved` and `stock_released` booleans alongside a strict `allowed_transitions` state machine, ensuring stock is reserved once and released once on cancellation/decline/expiry.
8. **How are duplicate shopping list submissions prevented?**
   - *Answer:* `submit_shopping_list()` locks the `ShoppingList` row (`with_for_update()`), verifies `status == "draft"`, transitions it to `"submitted"`, and rejects duplicate submissions with `409`.
9. **Why use bulk `UNNEST` updates in `india_transactions.py`?**
   - *Answer:* Updating 25K+ `StoreProduct` rows individually took >5 minutes; set-based SQL `UPDATE ... FROM unnest(...)` reconciles stock in seconds.

## C. Authentication & Tenant Isolation (Q10–Q14)
10. **Why pre-hash passwords with SHA-256 before `bcrypt`?**
    - *Answer:* Standard `bcrypt` silently truncates passwords at 72 bytes. Pre-hashing with SHA-256 + base64 (`$sha256-bcrypt$` prefix) preserves entropy beyond 72 bytes while remaining backwards-verified via `needs_password_rehash()`.
11. **How is privilege escalation prevented during retailer registration?**
    - *Answer:* `POST /api/v1/auth/register` rejects `role="admin"` (`403`) and assigns `role="customer"`, `retailer_status="pending"` to retailer applicants until an Admin approves via `POST /api/v1/admin/retailers/{id}/review`.
12. **What claims are enforced on JWT validation?**
    - *Answer:* `sub`, `role`, `iss`, `aud`, `iat`, `exp`, and `_require_signing_key()` rejects placeholder keys in production.
13. **How is cross-retailer data isolation enforced?**
    - *Answer:* Every store-scoped endpoint calls `require_store_access(db, current_user, store_id)` or `get_accessible_store_ids()`, checking `Store.owner_id` or active `StoreStaff` permissions.
14. **What is the XSS trade-off of `localStorage` JWT storage?**
    - *Answer:* `localStorage` is simple for SPA headers (`Authorization: Bearer`) and cleared on 401 (`stockali:session-expired`), though HttpOnly cookies would further mitigate XSS in a commercial deployment.

## D. Kafka, Apicurio & Outbox (Q15–Q19)
15. **Why use the Transactional Outbox pattern instead of publishing directly to Kafka in route handlers?**
    - *Answer:* Direct Kafka publish + DB commit is a dual-write problem; if one fails, state diverges. Writing to `outbox_events` in the same ACID DB transaction guarantees eventual publication.
16. **How does Apicurio Registry enforce schema governance?**
    - *Answer:* 6 domain schemas are registered in Apicurio; invalid payloads fail validation and are routed to `dead_letter_events` (verified in `test_apicurio_all_six_schemas_and_rejection`).
17. **What happens if a consumer reads duplicate events from Kafka?**
    - *Answer:* `consume_and_persist_events()` and Silver deduplication deduplicate on `event_id` and track `duplicates_dropped` in `pipeline_runs`.
18. **Why did `test_real_business_workflows_outbox_kafka_and_medallion` need `max_messages=2000`?**
    - *Answer:* A fresh consumer group reads from earliest offset; once cumulative test messages on the topic exceeded 300, `max_messages=300` stopped before reaching the newly published malformed test message.
19. **How is lineage tracked across Bronze/Silver/Gold?**
    - *Answer:* `DataLineage` and `DataQualityCheck` tables record `source_uri`, `target_uri`, `layer_from`, `layer_to`, and `record_count` per `run_id`.

## E. Spark & Structured Streaming (Q20–Q25)
20. **Why did `batch_analytics.py` switch from `createDataFrame(pdf)` to `read_pg_jdbc()`?**
    - *Answer:* Loading 392K+ sales via pandas into a Spark `LocalRelation` exhausted the 640m JVM driver heap (`OutOfMemoryError`). JDBC streaming processes partitions without materializing the full table on the driver.
21. **Why is `spark.sql.sources.partitionOverwriteMode=dynamic` required?**
    - *Answer:* Static overwrite deletes all historical partitions (`event_date`) in Silver/Gold when writing a single date's batch; dynamic mode overwrites only the partitions present in the DataFrame.
22. **How honest is Spark's deployment scale in STOCKALI?**
    - *Answer:* It runs in `local[2]` single-node mode inside a `1.25 GiB` Docker container—suitable for academic verification, not claimed as a multi-node production cluster.
23. **How is Spark-to-PostgreSQL reconciliation verified?**
    - *Answer:* `/api/v1/observability/spark/reconciliation` compares PG `COUNT(*)`, `SUM(units_sold)`, and `SUM(revenue)` against Spark Gold `daily_sales_by_store_product/` (`392,274` rows, `1,415,601` units, `₹193,634,719.71`, `revenue_diff: 0.0`).
24. **Why did Spark show a 2-unit / ₹85 drift earlier before re-running `batch_analytics.py`?**
    - *Answer:* Gold Parquet was stale from an earlier run when 2 test sale units existed in PostgreSQL before cleanup; re-running `batch_analytics.py` eliminated the drift completely.
25. **How does Structured Streaming isolate its Silver output from batch Silver?**
    - *Answer:* Streaming writes to `s3a://stockali-silver/spark-stream/events/` with its own checkpoint volume (`spark_checkpoints`) and consumer group (`stockali-spark-streaming`).

## F. GraphX (Q26–Q30)
26. **What caused `CustomerInterestGraph` to stall and OOM on the expanded dataset?**
    - *Answer:* It `.collect()`ed 80K+ interactions to the driver, used `sc.parallelize()` (creating ~3.6 MiB `ParallelCollectionPartition` closures across hundreds of `LabelPropagation` stages), and ran four simultaneous `collectAsMap()` calls on the driver.
27. **How did the refactor fix `CustomerInterestGraph`?**
    - *Answer:* Distributed RDD mapping + `reduceByKey(..., 8)`, `PartitionStrategy.EdgePartition2D`, `StorageLevel.MEMORY_AND_DISK`, distributed `leftOuterJoin` for graph metrics, and persisted DataFrames—running `277,398` vertices and `499,411` edges in `110s` at `55.2%` memory.
28. **How is customer privacy protected in `CustomerInterestGraph`?**
    - *Answer:* Raw `session_id`s are SHA-256 pseudonymized (`sess_<12hex>`), zero user emails/IDs/PII are stored, and `test_graphx_parquet_integrity_reconciliation_and_privacy` asserts no `@` characters appear in labels.
29. **Why does `ProductAssociationGraph` use `customer_events` sessions instead of same-day `sales`?**
    - *Answer:* `sales` has no basket `transaction_id` across SKUs, so grouping same-day sales at a store would falsely associate unrelated customers' purchases.
30. **How does the Graph Explorer UI handle 277K-vertex graphs safely?**
    - *Answer:* `/api/v1/graphs/{type}/subgraph` returns a bounded sample (`max_edges` ≤ 120) with `sampled=True` so Cytoscape.js never freezes the browser.

## G. ML Methodology, F0–F3 & Temporal Leakage (Q31–Q42)
31. **Define tiers F0, F0+, F1, F2, F3.**
    - *Answer:* `F0` = sales + calendar + price; `F0+` = `F0` + inventory/stockouts; `F1` = `F0+` + views/searches; `F2` = `F1` + `oos_search` + `notify_me`; `F3` = `F2` + `unavailable_pickup`.
32. **Why is F2 vs F0+ the key research comparison?**
    - *Answer:* Comparing `F2` against `F0+` isolates the incremental predictive value of unmet-demand signals (`oos_search`, `notify_me`) beyond inventory availability alone.
33. **Why does `is_weekend` exclude Friday (`dayofweek >= 5`)?**
    - *Answer:* Python `dayofweek` maps Monday=0..Friday=4, Saturday=5, Sunday=6; an earlier bug (`>= 4`) misclassified Friday as a weekend.
34. **What was the temporal leakage bug (`ML-02`) and how was it fixed?**
    - *Answer:* Evaluation previously computed rolling/lag features using test-horizon actuals (teacher forcing), whereas serving froze features at `last_date`. `build_fixed_origin_horizon_features()` now computes features identically at the forecast origin.
35. **Why are "observed sales", "estimated demand", and "unmet demand" kept separate?**
    - *Answer:* Observed sales are censored by stockouts; conflating them with estimated demand or customer signals corrupts both accounting and ML target interpretation.
36. **What happens when an F2 forecast is missing for a SKU?**
    - *Answer:* Replenishment returns `forecast_status="unavailable"` and `suggested_reorder_qty=0` rather than a hardcoded fallback `(7.0, 1.5)`.
37. **Why use Croston and SBA as baselines?**
    - *Answer:* Retail SKU demand is often intermittent (many zero-sale days); Croston and SBA separate demand size from inter-demand interval.
38. **Why use `per_series_mase()` instead of global MASE?**
    - *Answer:* Computing seasonal differences across a concatenated panel creates false jumps at `(store_id, product_id)` boundaries. Per-series MASE computes each SKU's naive seasonal scale independently and macro-averages valid series.
39. **Why use moving-block bootstrap (`block_size=7`) for WAPE confidence intervals?**
    - *Answer:* Daily forecast errors are serially correlated (weekly seasonality); IID row bootstrap underestimates variance, whereas 7-day block bootstrap preserves weekly autocorrelation.
40. **How are zero-demand or zero-scale series handled in evaluation?**
    - *Answer:* Undefined WAPE/MASE are stored as `NULL` (`None`) with `evaluation_status="invalid_zero_demand"` / `"invalid_zero_scale"` instead of `0.0`/`1.0`.
41. **Why is `F2` WAPE (42.80%) close to `F0+` (44.60% / 56.45%) on this dataset?**
    - *Answer:* On a synthetic dataset where the evaluation target is *observed* (inventory-censored) sales, inventory features (`F0+`) explain stock-constrained sales directly, while unmet-demand signals (`F2`) reflect *uncensored* demand intent.
42. **How is store-level isolation enforced in ML training?**
    - *Answer:* `run_ml_pipeline(target_store_ids=...)` scopes `Forecast` and `ReplenishmentRecommendation` deletion/insertion strictly to `target_store_ids`, preventing one retailer's run from wiping another's forecasts.

## H. Synthetic Provenance, Localization & System Limitations (Q43–Q52)
43. **How is synthetic data provenance enforced?**
    - *Answer:* Records carry `is_synthetic=True`, `dataset_version="india-ecosystem-v1"`, `synthetic_dataset_runs` provenance rows, and UI/API `[SYNTHETIC]` badges + non-dismissible `ResearchDisclaimer`.
44. **What makes the Indian synthetic dataset reproducible?**
    - *Answer:* Fixed `seed=42`, deterministic UUIDv5 (`det_uuid(STOCKALI_INDIA_NS, ...)`), and idempotent `ON CONFLICT DO NOTHING` upserts.
45. **How does the Dual-Layer UX prevent technical leakage to everyday users?**
    - *Answer:* Customer and Retailer Operational Mode uses light surfaces, everyday wording, and hides `PostGIS`/`F0`–`F3`/`WAPE`/`MASE`; Dark Intelligence Mode isolates advanced analytics under `/forecasts`, `/signals`, `/research`, `/dashboard/command-center`, and `/dashboard/graph-explorer`.
46. **How is EN/TE/HI/PA localization verified against missing keys?**
    - *Answer:* `i18n_parity.test.tsx` asserts that `te`, `hi`, and `pa` dictionaries have the exact same sorted key set as `en` with zero empty strings, while preserving `F0`–`F3`/`WAPE`/`MASE`/`GraphX`.
47. **Why was a dedicated Supplier Portal (`SUP-01`) not implemented?**
    - *Answer:* The original B2C/B2B/Admin spec has no `supplier` user role; supplier attributes are consolidated on `CustomRestockCategory` and `RestockRecord.supplier_confirmed` (documented as Scope Decision B+C).
48. **Why are M5 benchmark tests skipped in CI/local runs?**
    - *Answer:* External Kaggle M5 CSVs (`data/raw/m5/`) are not bundled due to licensing/size; `pytest.mark.skipif(not M5_DIR.exists())` keeps synthetic pipelines decoupled.
49. **What is the limitation of `scheduler.py`'s overlap lock?**
    - *Answer:* It uses a process-local lock (`lock_scope="process_local_single_worker"`); multi-worker Uvicorn would require a PostgreSQL advisory lock.
50. **Why did `frontend` need `ca-certificates` in `Dockerfile`?**
    - *Answer:* `node:24-slim` lacked system CA roots for `pnpm` registry TLS verification; adding `ca-certificates` resolved `SEC-NEXT` cleanly without disabling TLS.
51. **What security vulnerability did `SEC-NEXT` resolve?**
    - *Answer:* Upgraded `next` from `15.0.4` to `15.5.29` and `react`/`react-dom` to `19.0.9` to patch CVE-2025-66478 (React2Shell) and related advisories.
52. **If given 3 more months, what would you improve first?**
    - *Answer:* Add live SMS/SMTP OTP verification, multi-worker DB advisory locks for the scheduler, real-world POS pilot data to test `F2` against true uncensored demand, and an explicit `supplier` role if B2B supplier onboarding is added.
