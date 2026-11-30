# Dataset Documentation
1. **Operational Synthetic Dataset (`is_synthetic=True`)**: `6` Bengaluru stores × `22` SKUs (`132` store-product series), `23,780+` daily sales rows, `23,760` daily inventory snapshots, and `customer_events` with SHA-256 pseudonymized `session_id`s. Explicitly labeled `[SYNTHETIC]` across all APIs and UI surfaces.
2. **External Real-World Benchmark (`is_synthetic=False`)**: Kaggle **M5 Forecasting** subset (`30` series, `F0` sales history only) stored and evaluated strictly isolated from synthetic operational series (`test_m5.py`, `test_spark_phase2.py`).
