# Customer Product Interest Network (`customer-interest`)

## Privacy & Pseudonymization
- Never queries `users` or `user_id`, and never exposes names, emails, or phone numbers.
- All `session_id` values are SHA-256 hashed to `sess_<12hex>` before vertex construction.

## Graph Schema & Signal Weights
- **Vertices:** Pseudonymous `session` nodes (`sess_<12hex>`) + `product` nodes.
- **Edges:** Aggregated `(session_hash, product_id)` interactions from `customer_events` + `restock_requests` with documented intent weights:
  - `view`: `1.0`
  - `search`: `1.5`
  - `oos_search`: `2.5`
  - `notify_me` / `restock` / `unavailable_pickup`: `3.0`
- **GraphX Algorithms:** `connectedComponents()`, `degrees`, `aggregateMessages` (weighted interest degree), `LabelPropagation.run(graph, 8)`.
