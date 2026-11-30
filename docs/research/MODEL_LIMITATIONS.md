# Model Limitations
1. Operational data (`is_synthetic=True`) is synthetically generated; results demonstrate pipeline methodology rather than commercial business proof.
2. `F2`/`F3` signals are sparse on the synthetic seed and do not outperform `F0+` WAPE.
3. Kaggle M5 (`is_synthetic=False`) contains `F0` sales history only (no local search/OOS signals).
4. Discount scenarios (`B2B-L-05`) use a clearly labeled heuristic rather than an empirical causal price-elasticity model.
