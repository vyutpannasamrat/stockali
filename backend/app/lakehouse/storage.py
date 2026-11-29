"""MinIO S3 Medallion Storage Client (Bronze / Silver / Gold)."""
import io
import logging
from typing import Any

import boto3
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
from botocore.client import Config
from botocore.exceptions import ClientError

from app.core.config import settings

logger = logging.getLogger(__name__)
MEDALLION_BUCKETS = ("bronze", "silver", "gold")


def get_s3_client():
    return boto3.client(
        "s3",
        endpoint_url=settings.minio_endpoint,
        aws_access_key_id=settings.minio_root_user,
        aws_secret_access_key=settings.minio_root_password,
        config=Config(signature_version="s3v4"),
        region_name="us-east-1",
    )


def ensure_medallion_buckets() -> dict[str, bool]:
    """Ensure bronze, silver, and gold buckets exist with versioning enabled."""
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
    """Serialize a DataFrame to Parquet and upload to MinIO Medallion bucket."""
    if bucket not in MEDALLION_BUCKETS:
        raise ValueError(f"Invalid Medallion bucket '{bucket}'")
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


def list_medallion_objects(bucket: str, prefix: str = "") -> list[dict[str, Any]]:
    """List objects and sizes inside a Medallion bucket."""
    s3 = get_s3_client()
    try:
        resp = s3.list_objects_v2(Bucket=bucket, Prefix=prefix)
    except ClientError:
        return []
    return [
        {
            "key": o["Key"],
            "size_bytes": o["Size"],
            "last_modified": o["LastModified"].isoformat(),
        }
        for o in resp.get("Contents", [])
    ]
