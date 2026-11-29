# Store–Product Bipartite Network (`store-product`)

## Graph Schema
- **Vertices (`28`):** `6` Store nodes (`store:<uuid>`, `label`, `region`) + `22` Product nodes (`product:<uuid>`, `label`, `category`).
- **Edges (`132`):** Verified `store_products` listings joined with historical `sales` (`is_active`, `current_stock`, `reorder_point`, `stock_status` [`in_stock`, `low_stock`, `out_of_stock`, `inactive`], `historical_units_sold`, `updated_at_utc`).
- Missing inventory is never treated as confirmed out-of-stock.

## GraphX Algorithms & Analytics
- `connectedComponents()`, `inDegrees`, `outDegrees`, `degrees`, `aggregateMessages` (weighted degree = `current_stock + historical_units_sold`), `LabelPropagation.run(graph, 8)`.
- Store-product coverage (`out_degree / total_products`), product availability coverage (`in_degree / total_stores`), and store category specialization (`communities/`).
- PageRank is not emphasized for this bipartite listing graph; degree coverage and stock-weighted connectivity are primary.
