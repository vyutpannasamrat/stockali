"""Spark 4.3.0 Batch Job: Bronze Events -> Schema Validation, UTC Normalization, Dedup -> Silver Parquet."""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone

import boto3
from pyspark.sql import functions as F
from pyspark.sql.types import StructType

from common import (
    BRONZE_BUCKET,
    CANONICAL_EVENT_TYPES,
    SILVER_BUCKET,
    build_spark_session,
    fetch_apicurio_artifact_ids,
    record_dq_check,
    record_lineage,
    record_pipeline_run,
)


def _read_bronze_events_union(spark):
    s3 = boto3.client(
        "s3",
        endpoint_url=os.environ.get("MINIO_ENDPOINT", "http://minio:9000"),
        aws_access_key_id=os.environ.get("MINIO_ROOT_USER", "stockali_minio"),
        aws_secret_access_key=os.environ.get("MINIO_ROOT_PASSWORD", "stockali_minio_secret"),
    )
    resp = s3.list_objects_v2(Bucket=BRONZE_BUCKET, Prefix="events/")
    keys = [o["Key"] for o in resp.get("Contents", []) if o["Key"].endswith(".parquet")]
    if not keys:
        return None
    dfs = []
    for k in keys:
        df_part = spark.read.parquet(f"s3a://{BRONZE_BUCKET}/{k}")
        for col_name in ("event_id", "event_type", "event_timestamp", "event_date", "store_id", "product_id", "event_source", "source_metadata", "raw_payload"):
            if col_name in df_part.columns:
                df_part = df_part.withColumn(col_name, F.col(col_name).cast("string"))
        dfs.append(df_part)
    out = dfs[0]
    for d in dfs[1:]:
        out = out.unionByName(d, allowMissingColumns=True)
    return out


def run_batch_events() -> dict:
    spark = build_spark_session("stockali-batch-events")
    bronze_path = f"s3a://{BRONZE_BUCKET}/events/"
    silver_path = f"s3a://{SILVER_BUCKET}/spark/events/"
    rejected_path = f"s3a://{BRONZE_BUCKET}/spark/rejected_events/"

    apicurio_artifacts = fetch_apicurio_artifact_ids()

    df_raw = _read_bronze_events_union(spark)
    if df_raw is None:
        summary = {
            "status": "skipped",
            "reason": f"No Bronze events found at {bronze_path}",
            "records_in": 0,
            "records_out": 0,
            "duplicates_dropped": 0,
            "rejected_count": 0,
        }
        print(json.dumps(summary))
        spark.stop()
        return summary

    records_in = df_raw.count()
    if records_in == 0:
        run_id = record_pipeline_run(
            "spark_batch_events", "silver", "success", 0, 0, 0, 0, {"note": "empty_bronze"}
        )
        summary = {
            "run_id": run_id,
            "status": "success",
            "records_in": 0,
            "records_out": 0,
            "duplicates_dropped": 0,
            "rejected_count": 0,
        }
        print(json.dumps(summary))
        spark.stop()
        return summary

    # Validate canonical envelope fields + UTC timestamp parsing
    payload_col = "raw_payload" if "raw_payload" in df_raw.columns else "payload"
    df_checked = (
        df_raw.withColumn("event_ts_utc", F.to_timestamp(F.col("event_timestamp")))
        .withColumn("payload_parsed", F.from_json(F.col(payload_col), StructType([])))
        .withColumn(
            "is_valid_envelope",
            F.col("event_id").isNotNull()
            & (F.length(F.trim(F.col("event_id"))) > 0)
            & F.col("event_type").isin(list(CANONICAL_EVENT_TYPES))
            & F.col("event_ts_utc").isNotNull()
            & F.col(payload_col).isNotNull()
            & (F.length(F.trim(F.col("schema_version").cast("string"))) >= 1),
        )
    )

    df_rejected = df_checked.filter(~F.col("is_valid_envelope")).drop("payload_parsed")
    rejected_count = df_rejected.count()
    if rejected_count > 0:
        df_rejected.write.mode("overwrite").parquet(rejected_path)

    df_valid = df_checked.filter(F.col("is_valid_envelope")).drop("payload_parsed", "is_valid_envelope")
    valid_before_dedup = df_valid.count()

    # Standardize identifiers and UTC timestamps, then deduplicate by event_id
    df_normalized = (
        df_valid.withColumn("store_id", F.lower(F.trim(F.coalesce(F.col("store_id"), F.lit("")))))
        .withColumn("product_id", F.lower(F.trim(F.coalesce(F.col("product_id"), F.lit("")))))
        .withColumn("event_timestamp_utc", F.date_format(F.col("event_ts_utc"), "yyyy-MM-dd'T'HH:mm:ss'Z'"))
        .withColumn("event_date", F.to_date(F.col("event_ts_utc")))
        .withColumn("processed_by", F.lit("spark-4.3.0-batch"))
        .withColumn("processed_at_utc", F.lit(datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")))
        .drop("event_ts_utc")
    )

    df_silver = df_normalized.dropDuplicates(["event_id"])
    records_out = df_silver.count()
    duplicates_dropped = valid_before_dedup - records_out

    df_silver.write.mode("overwrite").partitionBy("event_date").parquet(silver_path)

    run_id = record_pipeline_run(
        pipeline_name="spark_batch_events",
        stage="silver",
        status="success",
        records_in=records_in,
        records_out=records_out,
        duplicates_dropped=duplicates_dropped,
        dlq_count=rejected_count,
        details={
            "engine": "apache-spark-4.3.0",
            "silver_uri": silver_path,
            "rejected_uri": rejected_path if rejected_count > 0 else None,
            "apicurio_artifacts_count": len(apicurio_artifacts),
        },
    )
    record_dq_check(
        run_id=run_id,
        check_name="spark_silver_events_validity_and_dedup",
        dataset="spark/events",
        layer="silver",
        passed=(records_out > 0 and rejected_count == 0),
        metric_value=float(records_out),
        details={
            "records_in": records_in,
            "records_out": records_out,
            "duplicates_dropped": duplicates_dropped,
            "rejected_count": rejected_count,
        },
    )
    record_lineage(
        run_id=run_id,
        source_uri=bronze_path,
        target_uri=silver_path,
        layer_from="bronze",
        layer_to="silver",
        record_count=records_out,
    )

    summary = {
        "run_id": run_id,
        "status": "success",
        "records_in": records_in,
        "records_out": records_out,
        "duplicates_dropped": duplicates_dropped,
        "rejected_count": rejected_count,
        "silver_uri": silver_path,
    }
    print(json.dumps(summary))
    spark.stop()
    return summary


if __name__ == "__main__":
    run_batch_events()
