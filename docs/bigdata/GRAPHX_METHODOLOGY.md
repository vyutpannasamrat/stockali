# GraphX Methodology & Network Semantics

## 1. Three Analytical Graphs
1. **`product-association` (22 vertices, 20 edges):**
   - **Definition:** Co-occurrence of products within anonymized customer browsing/search sessions (`CustomerEvent`).
   - **Honesty note:** This represents **session co-occurrence**, **not** POS market-basket co-purchase transactions.
2. **`store-product` (28 vertices, 132 edges):**
   - **Definition:** Bipartite network connecting stores and products, weighted by inventory availability, sales activity, and unmet demand signals.
3. **`customer-interest` (80,374 vertices, 80,448 edges):**
   - **Definition:** Bipartite network connecting anonymized session nodes to products/categories.
   - **Privacy:** Session identifiers are SHA-256 hashed (`sess_<12hex>`). Zero PII (no emails, names, or phone numbers) is stored in GraphX Parquet outputs (`test_graphx_phase3.py` verifies no `@` symbols or unhashed IDs exist).

## 2. Graph Algorithms Applied
- **Degree & Weighted Degree:** Identifies hub products, high-assortment stores, and high-engagement sessions.
- **PageRank:** Ranks structural importance across the product-association and store-product graphs.
- **Connected Components / Label Propagation:** Groups closely associated products and store clusters for the `/dashboard/graph-explorer` UI.
