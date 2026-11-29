# STOCKALI V3 — Phase 3 Architecture: Apache Spark GraphX Engine

## Overview
Phase 3 introduces genuine distributed graph analytics using **Apache Spark 4.3.0 GraphX** (`spark-graphx_2.13:4.3.0`) written in **Scala 2.13.18** on **Java 21**, reading directly from PostgreSQL 16 via JDBC and persisting versioned Parquet outputs to MinIO (`stockali-gold/graphx/`).

## Technology Stack
| Component | Version / Artifact |
|---|---|
| Processing Engine | Apache Spark `4.3.0` (`local[2]`, `640m` driver memory) |
| Graph Engine | `org.apache.spark:spark-graphx_2.13:4.3.0` |
| Language & Runtime | Scala `2.13.18`, Java `21.0.13.1+2-LTS` |
| JDBC Source | `org.postgresql:postgresql:42.7.4` |
| Object Storage | MinIO (`stockali-gold/graphx/`) via `hadoop-aws:3.5.0` |
| API & Explorer | FastAPI `/api/v1/graphs/*` + Next.js 15 `/dashboard/graph-explorer` (Cytoscape.js) |

## MinIO Output Layout
- `s3a://stockali-gold/graphx/runs/` — append-only run history (`GraphRunSummary`)
- `s3a://stockali-gold/graphx/{product-association,store-product,customer-interest}/runs/<run_id>/{vertices,edges,communities,summary}/`
- `s3a://stockali-gold/graphx/{product-association,store-product,customer-interest}/latest/{vertices,edges,communities,summary}/`

## Vertex ID Namespace Discipline
All `VertexId`s are deterministic 63-bit positive `Long` values derived from `SHA-256("<namespace>:<entity_id>")`, preventing ID collisions across `store`, `product`, and `session` namespaces.
