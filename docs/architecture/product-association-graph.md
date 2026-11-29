# Product Association Graph (`product-association`)

## Data Source & Transaction Boundary
- **Source:** `products` and `customer_events` in PostgreSQL.
- **Important Data Limitation:** `public.sales` is daily store-product aggregated (`uq_sales_store_prod_date`) and contains **no `transaction_id` or basket ID**. Same-day unrelated sales are **not** treated as a basket.
- **Valid Boundary:** Co-occurrence is computed strictly from pseudonymous multi-product `session_id`s in `customer_events` (`count(DISTINCT product_id) >= 2`).

## Graph Schema & Algorithms
- **Vertices:** `22` products (`vertex_id`, `entity_id`, `label`, `category`, `degree`, `weighted_degree`, `pagerank`, `component_id`, `community_id`, `is_isolated`).
- **Directed Edges:** `co_occurrence_count`, `support`, `confidence`, `lift`.
- **GraphX Algorithms:** `connectedComponents()`, `degrees`, `aggregateMessages` (weighted degree), `pageRank(0.001)`, `LabelPropagation.run(graph, 10)`.
- Co-occurrence does not imply causation.
