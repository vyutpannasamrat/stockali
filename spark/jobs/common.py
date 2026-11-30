"""Shared Spark 4.3.0 session builder, S3A MinIO config, and PostgreSQL observability helpers."""
from __future__ import annotations

import glob
import json
import os
import uuid
from datetime import datetime, timezone
from typing import Any

import psycopg2
import requests
from pyspark.sql import SparkSession
from pyspark.sql.types import IntegerType, StringType, StructField, StructType

BRONZE_BUCKET = "stockali-bronze"
SILVER_BUCKET = "stockali-silver"
GOLD_BUCKET = "stockali-gold"

DOMAIN_TOPICS = (
    "stockali.sales.events",
    "stockali.inventory.events",
    "stockali.customer.events",
    "stockali.restock.events",
    "stockali.pickup.events",
)

CANONICAL_EVENT_TYPES = {
    "sale.recorded",
    "inventory.updated",
    "customer.search",
    "customer.view",
    "customer.oos_search",
    "restock.requested",
    "pickup.unavailable",
    "pickup.requested",
}

EVENT_ENVELOPE_SCHEMA = StructType(
    [
        StructField("event_id", StringType(), True),
        StructField("event_type", StringType(), True),
        StructField("event_timestamp", StringType(), True),
        StructField("store_id", StringType(), True),
        StructField("product_id", StringType(), True),
        StructField("event_source", StringType(), True),
        StructField("schema_version", StringType(), True),
        StructField("payload", StringType(), True),
    ]
)


def build_spark_session(app_name: str, extra_conf: dict[str, str] | None = None) -> SparkSession:
    """Create a SparkSession configured for local[2], MinIO S3A, and pre-baked Kafka JARs."""
    jars = sorted(glob.glob("/opt/spark-jars/*.jar"))
    builder = (
        SparkSession.builder.appName(app_name)
        .master(os.environ.get("SPARK_MASTER", "local[2]"))
        .config("spark.driver.memory", os.environ.get("SPARK_DRIVER_MEMORY", "640m"))
        .config("spark.sql.shuffle.partitions", os.environ.get("SPARK_SHUFFLE_PARTITIONS", "4"))
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.sql.sources.partitionOverwriteMode", "dynamic")
        .config("spark.ui.enabled", "false")
        .config("spark.sql.parquet.datetimeRebaseModeInWrite", "CORRECTED")
        .config("spark.hadoop.fs.s3a.endpoint", os.environ.get("MINIO_ENDPOINT", "http://minio:9000"))
        .config("spark.hadoop.fs.s3a.access.key", os.environ.get("MINIO_ROOT_USER", "stockali_minio"))
        .config("spark.hadoop.fs.s3a.secret.key", os.environ.get("MINIO_ROOT_PASSWORD", "stockali_minio_secret"))
        .config("spark.hadoop.fs.s3a.path.style.access", "true")
        .config("spark.hadoop.fs.s3a.connection.ssl.enabled", "false")
        .config("spark.hadoop.fs.s3a.impl", "org.apache.hadoop.fs.s3a.S3AFileSystem")
        .config(
            "spark.hadoop.fs.s3a.aws.credentials.provider",
            "org.apache.hadoop.fs.s3a.SimpleAWSCredentialsProvider",
        )
        .config("spark.hadoop.mapreduce.fileoutputcommitter.algorithm.version", "2")
        .config("spark.hadoop.fs.s3a.directory.marker.retention", "keep")
    )
    if jars:
        builder = builder.config("spark.jars", ",".join(jars))
    if extra_conf:
        for k, v in extra_conf.items():
            builder = builder.config(k, v)
    spark = builder.getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    return spark


def get_pg_conn():
    """Return a psycopg2 connection to the STOCKALI PostgreSQL database."""
    return psycopg2.connect(
        host=os.environ.get("POSTGRES_HOST", "db"),
        port=int(os.environ.get("POSTGRES_PORT", "5432")),
        user=os.environ.get("POSTGRES_USER", "stockali"),
        password=os.environ.get("POSTGRES_PASSWORD", "stockali_secret"),
        dbname=os.environ.get("POSTGRES_DB", "stockali"),
    )


def read_pg_jdbc(spark: SparkSession, query: str):
    """Stream a PostgreSQL query into a Spark DataFrame via JDBC (avoids LocalRelation heap OOM)."""
    host = os.environ.get("POSTGRES_HOST", "db")
    port = os.environ.get("POSTGRES_PORT", "5432")
    dbname = os.environ.get("POSTGRES_DB", "stockali")
    url = f"jdbc:postgresql://{host}:{port}/{dbname}"
    return (
        spark.read.format("jdbc")
        .option("url", url)
        .option("dbtable", f"({query}) AS _q")
        .option("user", os.environ.get("POSTGRES_USER", "stockali"))
        .option("password", os.environ.get("POSTGRES_PASSWORD", "stockali_secret"))
        .option("driver", "org.postgresql.Driver")
        .option("fetchsize", "10000")
        .load()
    )


def record_pipeline_run(
    pipeline_name: str,
    stage: str,
    status: str,
    records_in: int,
    records_out: int,
    duplicates_dropped: int = 0,
    dlq_count: int = 0,
    details: dict[str, Any] | None = None,
) -> str:
    """Insert a completed/failed PipelineRun row into PostgreSQL and return its UUID."""
    run_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc)
    conn = get_pg_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO pipeline_runs
                  (id, pipeline_name, stage, status, records_in, records_out,
                   duplicates_dropped, dlq_count, metadata_json, started_at, finished_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    run_id,
                    pipeline_name,
                    stage,
                    status,
                    int(records_in),
                    int(records_out),
                    int(duplicates_dropped),
                    int(dlq_count),
                    json.dumps(details or {}),
                    now,
                    now,
                ),
            )
        conn.commit()
    finally:
        conn.close()
    return run_id


def record_dq_check(
    run_id: str,
    check_name: str,
    dataset: str,
    layer: str,
    passed: bool,
    metric_value: float,
    details: dict[str, Any] | None = None,
) -> None:
    """Persist a DataQualityCheck row into PostgreSQL."""
    conn = get_pg_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO data_quality_checks
                  (id, run_id, check_name, dataset, layer, passed, metric_value, threshold, details, checked_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    str(uuid.uuid4()),
                    run_id,
                    check_name,
                    dataset,
                    layer,
                    bool(passed),
                    float(metric_value),
                    0.0,
                    json.dumps(details or {}),
                    datetime.now(timezone.utc),
                ),
            )
        conn.commit()
    finally:
        conn.close()


def record_lineage(
    run_id: str,
    source_uri: str,
    target_uri: str,
    layer_from: str,
    layer_to: str,
    record_count: int,
) -> None:
    """Persist a DataLineage row into PostgreSQL."""
    conn = get_pg_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO data_lineage
                  (id, run_id, source_uri, target_uri, layer_from, layer_to, record_count, recorded_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    str(uuid.uuid4()),
                    run_id,
                    source_uri,
                    target_uri,
                    layer_from,
                    layer_to,
                    int(record_count),
                    datetime.now(timezone.utc),
                ),
            )
        conn.commit()
    finally:
        conn.close()


def fetch_apicurio_artifact_ids() -> list[str]:
    """Fetch registered artifact IDs from Apicurio Registry if reachable."""
    base = os.environ.get("APICURIO_REGISTRY_URL", "http://apicurio:8080/apis/registry/v2")
    try:
        resp = requests.get(f"{base}/groups/stockali/artifacts", timeout=5)
        if resp.status_code == 200:
            data = resp.json()
            return [a["id"] for a in data.get("artifacts", [])]
    except Exception:
        pass
    return []
