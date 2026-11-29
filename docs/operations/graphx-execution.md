# GraphX Execution & Operations Guide

## Running GraphX Pipelines (Scala 2.13)
```powershell
# Ensure lakehouse + db + spark profile are running
docker compose --profile lakehouse --profile spark up -d

# Run deterministic GraphX self-test + all 3 graph pipelines
docker compose exec -T spark bash /opt/spark-jobs/run_graphx.sh --graph all

# Run a single graph pipeline
docker compose exec -T spark bash /opt/spark-jobs/run_graphx.sh --graph store-product
docker compose exec -T spark bash /opt/spark-jobs/run_graphx.sh --graph product-association
docker compose exec -T spark bash /opt/spark-jobs/run_graphx.sh --graph customer-interest
```

## API & Frontend Explorer
- **API Routes (RBAC: `retailer`, `admin`):**
  - `GET /api/v1/graphs`
  - `GET /api/v1/graphs/runs`
  - `GET /api/v1/graphs/{graph_type}/summary`
  - `GET /api/v1/graphs/{graph_type}/vertices`
  - `GET /api/v1/graphs/{graph_type}/edges`
  - `GET /api/v1/graphs/{graph_type}/communities`
  - `GET /api/v1/graphs/{graph_type}/vertices/{vertex_id}/neighbors`
  - `GET /api/v1/graphs/{graph_type}/subgraph` (bounded `<= 150` edges for Cytoscape.js)
- **Frontend Route:** `/dashboard/graph-explorer`
