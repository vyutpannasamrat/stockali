# STOCKALI — System Architecture

## Overview
STOCKALI is a two-sided local-commerce and retail-intelligence platform connecting local consumers (B2C) and neighborhood retailers (B2B) with an integrated Big Data (Kafka, Apicurio, MinIO, Spark 4.3.0), Graph Intelligence (Spark GraphX Scala 2.13), and ML Research (`F0`–`F3`) backbone.

## Core Services (`docker-compose.yml`)
- **Core Profile (always running):**
  - `db`: PostgreSQL 16 + PostGIS 3.5 (`postgis/postgis:16-3.5`, Alembic `0005`, 34+ domain & platform tables).
  - `backend`: Python 3.12 + FastAPI + SQLAlchemy 2 async + Pydantic v2 + ML (`scikit-learn`, `XGBoost`, `LightGBM`).
  - `frontend`: Next.js 15 + TypeScript + Tailwind CSS + Recharts + Leaflet + Cytoscape.js (`3.35.0`).
- **Lakehouse Profile (`lakehouse`):**
  - `minio`: S3-compatible object storage (`stockali-bronze`, `stockali-silver`, `stockali-gold`).
- **Streaming Profile (`streaming`):**
  - `kafka`: Apache Kafka `3.8.1` (KRaft mode, 5 domain topics + `stockali.events.dlq`).
  - `apicurio`: Apicurio Registry `2.6.2.Final` (6 versioned JSON Schemas).
- **Spark Profile (`spark`):**
  - `spark`: `eclipse-temurin:21-jre-noble` + Python 3.12 + PySpark `4.3.0` + Scala `2.13.18` + `spark-graphx_2.13:4.3.0` (`local[2]`, `640m` driver memory, `1280m` `mem_limit`).

## Data & Event Flows
1. **Operational Writes & Outbox:** Customer/Retailer POST endpoints mutate PostgreSQL and atomically insert `OutboxEvent` rows, flushed to Kafka with Apicurio JSON Schema validation (`GET /api/v1/products` remains strictly read-only).
2. **Medallion Lakehouse:** Spark Batch (`batch_events.py`, `batch_analytics.py`, `batch_m5.py`, `batch_ml_features.py`) and Spark Structured Streaming (`streaming_events.py`) write Parquet to MinIO Bronze/Silver/Gold with checkpoint recovery.
3. **GraphX Engine (Scala 2.13):** Reads PostgreSQL via JDBC (`postgresql-42.7.4.jar`) and persists `product-association`, `store-product`, and `customer-interest` Parquet outputs to `s3a://stockali-gold/graphx/`.
