# Reproducibility Guide
- **ML Unit & Evaluation Tests**: `docker exec stockali_backend pytest tests/test_evaluation.py tests/test_forecasters.py tests/test_m5.py -v` (`random_seed=42`, `n_folds=4`).
- **Spark ML Feature Generation**: `docker exec stockali_spark python3 /opt/spark-jobs/batch_ml_features.py`.
- **Inspect Persisted Experiments**: `GET /api/v1/forecasts/models/performance` and `GET /api/v1/ds/eda-summary`.
