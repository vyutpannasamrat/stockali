"""Spark 4.3.0 Structured Streaming Job: Kafka 5 Topics -> Watermarked Dedup -> MinIO Silver/Gold + Checkpoints."""
from __future__ import annotations

import argparse
import json
import os
import signal
import sys
from datetime import datetime, timezone

from pyspark.sql import functions as F

from common import (
    BRONZE_BUCKET,
    CANONICAL_EVENT_TYPES,
    DOMAIN_TOPICS,
    EVENT_ENVELOPE_SCHEMA,
    GOLD_BUCKET,
    SILVER_BUCKET,
    build_spark_session,
    record_dq_check,
    record_pipeline_run,
)

CHECKPOINT_ROOT = "/opt/spark-checkpoints"
STATUS_FILE = os.path.join(CHECKPOINT_ROOT, "streaming_status.json")


def _write_status(payload: dict) -> None:
    os.makedirs(CHECKPOINT_ROOT, exist_ok=True)
    with open(STATUS_FILE, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)


def run_streaming(available_now: bool = False, max_seconds: int = 0) -> dict:
    spark = build_spark_session(
        "stockali-structured-streaming",
        extra_conf={
            "spark.sql.streaming.schemaInference": "true",
        },
    )

    bootstrap = os.environ.get("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
    topics_csv = ",".join(DOMAIN_TOPICS)

    df_kafka = (
        spark.readStream.format("kafka")
        .option("kafka.bootstrap.servers", bootstrap)
        .option("subscribe", topics_csv)
        .option("kafka.group.id", "stockali-spark-streaming")
        .option("startingOffsets", "earliest")
        .option("failOnDataLoss", "false")
        .load()
    )

    df_parsed = (
        df_kafka.select(
            F.col("topic").alias("kafka_topic"),
            F.col("partition").alias("kafka_partition"),
            F.col("offset").alias("kafka_offset"),
            F.col("timestamp").alias("kafka_timestamp"),
            F.col("value").cast("string").alias("raw_value"),
        )
        .withColumn("envelope", F.from_json(F.col("raw_value"), EVENT_ENVELOPE_SCHEMA))
        .select(
            "kafka_topic",
            "kafka_partition",
            "kafka_offset",
            "kafka_timestamp",
            "raw_value",
            "envelope.*",
        )
        .withColumn("event_ts_utc", F.to_timestamp(F.col("event_timestamp")))
        .withColumn(
            "is_valid_envelope",
            F.col("event_id").isNotNull()
            & (F.length(F.trim(F.col("event_id"))) > 0)
            & F.col("event_type").isin(list(CANONICAL_EVENT_TYPES))
            & F.col("event_ts_utc").isNotNull()
            & F.col("payload").isNotNull(),
        )
    )

    silver_stream_path = f"s3a://{SILVER_BUCKET}/spark-stream/events/"
    gold_stream_path = f"s3a://{GOLD_BUCKET}/spark-stream/event_counts_by_type/"
    rejected_stream_path = f"s3a://{BRONZE_BUCKET}/spark-stream/rejected_events/"

    stats = {"batches_processed": 0, "valid_records": 0, "rejected_records": 0}

    def _process_valid_batch(batch_df, batch_id: int) -> None:
        cnt = batch_df.count()
        if cnt == 0:
            return
        df_clean = (
            batch_df.drop("raw_value", "is_valid_envelope")
            .withColumn("store_id", F.lower(F.trim(F.coalesce(F.col("store_id"), F.lit("")))))
            .withColumn("product_id", F.lower(F.trim(F.coalesce(F.col("product_id"), F.lit("")))))
            .withColumn("event_date", F.to_date(F.col("event_ts_utc")))
            .withColumn("processed_by", F.lit("spark-4.3.0-streaming"))
        )
        df_clean.write.mode("append").partitionBy("event_date").parquet(silver_stream_path)

        df_agg = df_clean.groupBy("event_date", "event_type", "store_id", "product_id").agg(
            F.count("*").alias("event_count"),
            F.max("event_ts_utc").alias("latest_event_ts_utc"),
        )
        df_agg.write.mode("append").parquet(gold_stream_path)

        stats["batches_processed"] += 1
        stats["valid_records"] += cnt
        run_id = record_pipeline_run(
            pipeline_name="spark_structured_streaming",
            stage="silver_gold_stream",
            status="success",
            records_in=cnt,
            records_out=cnt,
            details={
                "batch_id": batch_id,
                "consumer_group": "stockali-spark-streaming",
                "silver_uri": silver_stream_path,
                "gold_uri": gold_stream_path,
            },
        )
        record_dq_check(
            run_id=run_id,
            check_name="spark_streaming_microbatch_valid",
            dataset="spark-stream/events",
            layer="silver",
            passed=True,
            metric_value=float(cnt),
            details={"batch_id": batch_id},
        )
        _write_status(
            {
                "status": "running" if not available_now else "completed",
                "consumer_group": "stockali-spark-streaming",
                "last_batch_id": batch_id,
                "valid_records_total": stats["valid_records"],
                "rejected_records_total": stats["rejected_records"],
                "updated_at_utc": datetime.now(timezone.utc).isoformat(),
            }
        )

    def _process_rejected_batch(batch_df, batch_id: int) -> None:
        cnt = batch_df.count()
        if cnt == 0:
            return
        batch_df.select("kafka_topic", "kafka_partition", "kafka_offset", "raw_value").write.mode("append").parquet(
            rejected_stream_path
        )
        stats["rejected_records"] += cnt
        record_pipeline_run(
            pipeline_name="spark_structured_streaming_dlq",
            stage="bronze_rejected",
            status="success",
            records_in=cnt,
            records_out=0,
            dlq_count=cnt,
            details={"batch_id": batch_id, "rejected_uri": rejected_stream_path},
        )

    # Watermarked & deduplicated valid stream:
    # - Event-time: `event_ts_utc` (from envelope `event_timestamp`); ingestion-time: `kafka_timestamp`.
    # - Watermark policy: 10-minute bounded lateness for real-time micro-batch deduplication.
    # - Late events arriving >10m after watermark are dropped from the streaming state store and
    #   reconciled authoritatively by the idempotent batch job (`batch_events.py`).
    df_valid_stream = (
        df_parsed.filter(F.col("is_valid_envelope"))
        .withWatermark("event_ts_utc", "10 minutes")
        .dropDuplicates(["event_id"])
    )
    df_rejected_stream = df_parsed.filter(~F.col("is_valid_envelope"))

    valid_writer = (
        df_valid_stream.writeStream.foreachBatch(_process_valid_batch)
        .option("checkpointLocation", os.path.join(CHECKPOINT_ROOT, "valid_events"))
        .queryName("stockali_valid_events_stream")
    )
    rejected_writer = (
        df_rejected_stream.writeStream.foreachBatch(_process_rejected_batch)
        .option("checkpointLocation", os.path.join(CHECKPOINT_ROOT, "rejected_events"))
        .queryName("stockali_rejected_events_stream")
    )

    if available_now:
        valid_writer = valid_writer.trigger(availableNow=True)
        rejected_writer = rejected_writer.trigger(availableNow=True)
    else:
        valid_writer = valid_writer.trigger(processingTime="10 seconds")
        rejected_writer = rejected_writer.trigger(processingTime="10 seconds")

    q_valid = valid_writer.start()
    q_rejected = rejected_writer.start()

    def _shutdown(signum, frame):
        q_valid.stop()
        q_rejected.stop()

    signal.signal(signal.SIGTERM, _shutdown)
    signal.signal(signal.SIGINT, _shutdown)

    if available_now:
        q_valid.awaitTermination()
        q_rejected.awaitTermination()
    elif max_seconds > 0:
        q_valid.awaitTermination(max_seconds)
        q_valid.stop()
        q_rejected.stop()
    else:
        spark.streams.awaitAnyTermination()

    _write_status(
        {
            "status": "stopped",
            "consumer_group": "stockali-spark-streaming",
            "valid_records_total": stats["valid_records"],
            "rejected_records_total": stats["rejected_records"],
            "updated_at_utc": datetime.now(timezone.utc).isoformat(),
        }
    )
    print(json.dumps(stats))
    spark.stop()
    return stats


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="STOCKALI Spark Structured Streaming Job")
    parser.add_argument("--available-now", action="store_true", help="Process all available Kafka offsets and exit.")
    parser.add_argument("--max-seconds", type=int, default=0, help="Stop cleanly after N seconds (0 = run until signal).")
    args = parser.parse_args()
    run_streaming(available_now=args.available_now, max_seconds=args.max_seconds)
