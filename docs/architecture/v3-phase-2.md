# STOCKALI V3 — Phase 2 Architecture: Apache Spark Batch & Structured Streaming

## Overview
Phase 2 introduces **Apache Spark 4.3.0** (`pyspark==4.3.0`, Scala 2.13, Java 21) on top of the Phase 1 Kafka KRaft, Apicurio Registry, MinIO Medallion (`stockali-bronze`, `stockali-silver`, `stockali-gold`), and PostgreSQL 16 + PostGIS foundation.

## Service & Resource Architecture
- **Docker Compose Profile:** `spark` (isolated from the default `core` MVP profile; does not start automatically with core).
- **Container:** `stockali_spark` (`spark/Dockerfile`, `eclipse-temurin:21-jre-noble` + Python 3.12 + PySpark 4.3.0 + pre-baked `spark-sql-kafka-0-10_2.13:4.3.0` and `hadoop-aws:3.5.0` JARs).
- **Execution Mode:** Single-node `local[2]`, `spark.driver.memory=640m`, `spark.sql.shuffle.partitions=4`, `mem_limit=1280m`.
- **State Persistence:** Named Docker volume `spark_checkpoints` mounted at `/opt/spark-checkpoints`.

## Isolation Guarantees
1. **Consumer Group Isolation:** Spark Structured Streaming uses `kafka.group.id=stockali-spark-streaming`, independent of Phase 1's Python consumer group (`stockali-bronze-consumer`).
2. **Storage Prefix Isolation:** Spark writes to `spark/` (batch) and `spark-stream/` (streaming) prefixes in MinIO so Phase 1 Python Medallion datasets remain intact and reconcilable.
3. **Dataset Separation:** Synthetic operational datasets (`is_synthetic=True`) and Kaggle M5 benchmark datasets (`is_synthetic=False`, `m5_benchmark/`) are processed in separate jobs and never merged.
4. **ML Signal-Tier Isolation:** `spark/jobs/batch_ml_features.py` outputs separate Parquet directories for `F0`, `F0_plus`, `F1`, `F2`, and `F3`, strictly enforcing `k >= 1` day lag windows and verifying no higher-tier columns leak into lower tiers.
