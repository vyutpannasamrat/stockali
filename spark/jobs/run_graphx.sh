#!/usr/bin/env bash
set -euo pipefail
JARS=$(ls /opt/spark-jars/*.jar | tr '\n' ',' | sed 's/,$//')
exec spark-submit \
  --class com.stockali.graphx.StockaliGraphXMain \
  --master "${SPARK_MASTER:-local[2]}" \
  --driver-memory "${SPARK_DRIVER_MEMORY:-640m}" \
  --jars "$JARS" \
  /opt/spark-jars/stockali-graphx_2.13-0.1.0.jar \
  "$@"
