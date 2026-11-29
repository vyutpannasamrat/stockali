# Spark Local Execution & Operations Guide

## Starting Spark Profile
```powershell
docker compose --profile lakehouse --profile streaming --profile spark up -d
```

## Running Spark Batch Jobs
```powershell
docker compose exec spark spark-submit /opt/spark-jobs/batch_events.py
docker compose exec spark spark-submit /opt/spark-jobs/batch_analytics.py
docker compose exec spark spark-submit /opt/spark-jobs/batch_m5.py
docker compose exec spark spark-submit /opt/spark-jobs/batch_ml_features.py
```

## Running Spark Structured Streaming
```powershell
# Bounded catch-up (processes all available Kafka offsets and exits)
docker compose exec spark spark-submit /opt/spark-jobs/streaming_events.py --available-now

# Continuous streaming (10s micro-batches, graceful stop via SIGTERM or --max-seconds)
docker compose exec spark spark-submit /opt/spark-jobs/streaming_events.py --max-seconds 60
```

## Memory & Resource Notes (3.718 GiB Docker Engine Limit)
- `stockali_spark` is capped at `mem_limit: 1280m` with `SPARK_DRIVER_MEMORY=640m`, `SPARK_MASTER=local[2]`, and `SPARK_SHUFFLE_PARTITIONS=4`.
- When idle (`tail -f /dev/null`), `stockali_spark` uses minimal RAM (<15 MiB).
- If running heavy Spark jobs alongside `frontend` dev server (`~760 MiB`), `kafka` (`~410 MiB`), `apicurio` (`~240 MiB`), `backend` (`~450 MiB`), and `minio` (`~130 MiB`), you can optionally stop `frontend` during batch-only Spark runs (`docker compose stop frontend`) to preserve extra headroom.
