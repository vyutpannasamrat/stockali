"""MinIO S3 Medallion Storage Client (stockali-bronze / stockali-silver / stockali-gold)."""
import io
import logging
from typing import Any

import boto3
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
from botocore.client import Config
from botocore.exceptions import BotoCoreError, ClientError

from app.core.config import settings

logger = logging.getLogger(__name__)

BRONZE_BUCKET = "stockali-bronze"
SILVER_BUCKET = "stockali-silver"
GOLD_BUCKET = "stockali-gold"
MEDALLION_BUCKETS = (BRONZE_BUCKET, SILVER_BUCKET, GOLD_BUCKET)


def get_s3_client():
    return boto3.client(
        "s3",
        endpoint_url=settings.minio_endpoint,
        aws_access_key_id=settings.minio_root_user,
        aws_secret_access_key=settings.minio_root_password,
        config=Config(
            signature_version="s3v4",
            connect_timeout=1,
            read_timeout=5,
            retries={"max_attempts": 1},
        ),
        region_name="us-east-1",
    )


def ensure_medallion_buckets() -> dict[str, bool]:
    """Ensure stockali-bronze, stockali-silver, and stockali-gold exist with versioning."""
    s3 = get_s3_client()
    status: dict[str, bool] = {}
    existing = {b["Name"] for b in s3.list_buckets().get("Buckets", [])}
    for bucket in MEDALLION_BUCKETS:
        if bucket not in existing:
            s3.create_bucket(Bucket=bucket)
        s3.put_bucket_versioning(
            Bucket=bucket,
            VersioningConfiguration={"Status": "Enabled"},
        )
        status[bucket] = True
    return status


def write_parquet_to_layer(bucket: str, key: str, df: pd.DataFrame) -> str:
    """Serialize a DataFrame to Snappy Parquet and upload to MinIO Medallion bucket."""
    if bucket not in MEDALLION_BUCKETS:
        raise ValueError(f"Invalid Medallion bucket '{bucket}'. Expected one of {MEDALLION_BUCKETS}")
    s3 = get_s3_client()
    table = pa.Table.from_pandas(df, preserve_index=False)
    buf = io.BytesIO()
    pq.write_table(table, buf, compression="snappy")
    buf.seek(0)
    s3.put_object(Bucket=bucket, Key=key, Body=buf.getvalue())
    return f"s3://{bucket}/{key}"


def read_parquet_from_layer(bucket: str, key: str) -> pd.DataFrame:
    """Download and deserialize a Parquet object from MinIO."""
    s3 = get_s3_client()
    obj = s3.get_object(Bucket=bucket, Key=key)
    buf = io.BytesIO(obj["Body"].read())
    return pq.read_table(buf).to_pandas()


def read_all_parquet_in_prefix(bucket: str, prefix: str = "") -> pd.DataFrame:
    """Read and concatenate all Parquet files under a prefix in a Medallion bucket."""
    objs = [o for o in list_medallion_objects(bucket, prefix) if o["key"].endswith(".parquet")]
    if not objs:
        return pd.DataFrame()
    frames = [read_parquet_from_layer(bucket, o["key"]) for o in objs]
    return pd.concat(frames, ignore_index=True)


def list_medallion_objects(bucket: str, prefix: str = "") -> list[dict[str, Any]]:
    """List objects and sizes inside a Medallion bucket."""
    s3 = get_s3_client()
    try:
        resp = s3.list_objects_v2(Bucket=bucket, Prefix=prefix)
    except (ClientError, BotoCoreError, OSError):
        return []
    return [
        {
            "key": o["Key"],
            "size_bytes": o["Size"],
            "last_modified": o["LastModified"].isoformat(),
        }
        for o in resp.get("Contents", [])
    ]


def put_private_object(key: str, data: bytes, content_type: str) -> str:
    """Store private binary object (verification docs / product images) in MinIO or private local fallback."""
    from pathlib import Path

    safe_key = key.lstrip("/").replace("..", "")
    try:
        ensure_medallion_buckets()
        s3 = get_s3_client()
        s3.put_object(Bucket=BRONZE_BUCKET, Key=safe_key, Body=data, ContentType=content_type)
        return f"s3://{BRONZE_BUCKET}/{safe_key}"
    except (ClientError, BotoCoreError, OSError):
        local_path = Path("/app/private_uploads") / safe_key
        local_path.parent.mkdir(parents=True, exist_ok=True)
        local_path.write_bytes(data)
        return f"local://{safe_key}"


def get_private_object(uri_or_key: str) -> bytes | None:
    """Read private binary object from MinIO or private local fallback."""
    from pathlib import Path

    if uri_or_key.startswith("s3://"):
        _, rest = uri_or_key.split("s3://", 1)
        bucket, key = rest.split("/", 1)
        try:
            s3 = get_s3_client()
            resp = s3.get_object(Bucket=bucket, Key=key)
            return resp["Body"].read()
        except (ClientError, BotoCoreError, OSError):
            return None

    rel = uri_or_key.replace("local://", "").lstrip("/").replace("..", "")
    local_path = Path("/app/private_uploads") / rel
    if local_path.exists():
        return local_path.read_bytes()
    return None
