"""Integration tests for Phase 1: MinIO Medallion, Apicurio Registry, Kafka KRaft, DLQ & Dedup."""
import uuid
from datetime import date

import httpx
import jsonschema
import pandas as pd
import pytest

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.lakehouse.storage import (
    ensure_medallion_buckets,
    list_medallion_objects,
    read_parquet_from_layer,
    write_parquet_to_layer,
)
from app.models import Product, Store
from app.streaming.pipeline import (
    consume_and_persist_events,
    get_kafka_topic_lag,
    materialize_medallion_foundation,
    publish_events,
)
from app.streaming.registry import (
    list_registered_artifacts,
    register_schemas,
    validate_against_registry,
)
from sqlalchemy import select


def _infra_available() -> bool:
    try:
        r = httpx.get(f"{settings.apicurio_registry_url.rstrip('/')}/groups/stockali/artifacts", timeout=2.0)
        return r.status_code in (200, 404)
    except Exception:
        return False


pytestmark = [
    pytest.mark.asyncio(loop_scope="session"),
    pytest.mark.skipif(not _infra_available(), reason="V3 streaming/lakehouse profiles not running"),
]


async def test_minio_medallion_parquet_roundtrip():
    buckets = ensure_medallion_buckets()
    assert buckets == {"bronze": True, "silver": True, "gold": True}

    df = pd.DataFrame({"id": ["a", "b"], "val": [10, 20]})
    uri = write_parquet_to_layer("bronze", "tests/smoke.parquet", df)
    assert uri == "s3://bronze/tests/smoke.parquet"
    df_back = read_parquet_from_layer("bronze", "tests/smoke.parquet")
    assert len(df_back) == 2
    assert list(df_back["val"]) == [10, 20]


async def test_apicurio_registry_validation():
    res = register_schemas()
    assert "customer-event-v1" in res
    assert "inventory-event-v1" in res
    arts = list_registered_artifacts()
    assert len(arts) >= 2

    with pytest.raises(jsonschema.ValidationError):
        validate_against_registry("customer-event-v1", {"bad": "payload"})


async def test_kafka_publish_consume_dedup_dlq_and_medallion():
    async with AsyncSessionLocal() as session:
        store = (await session.execute(select(Store).limit(1))).scalar_one()
        prod = (await session.execute(select(Product).limit(1))).scalar_one()

        uniq = uuid.uuid4().hex[:10]
        valid_ev = {
            "event_id": str(uuid.uuid4()),
            "store_id": str(store.id),
            "product_id": str(prod.id),
            "session_id": f"test_sess_{uniq}",
            "event_type": "oos_search",
            "event_date": date.today().isoformat(),
            "is_synthetic": True,
            "schema_version": "1.0.0",
        }
        dup_ev = {**valid_ev, "event_id": str(uuid.uuid4())}
        bad_ev = {"event_id": "bad12345", "invalid_field": True}

        receipts = publish_events([valid_ev, dup_ev], validate_before_send=True)
        assert len(receipts) == 2
        # Send malformed event bypassing producer validation to test consumer DLQ
        publish_events([bad_ev], validate_before_send=False)

        result = await consume_and_persist_events(
            session,
            group_id=f"test-group-{uniq}",
            max_messages=100,
            timeout_s=5.0,
        )
        assert result["records_in"] >= 3
        assert result["records_out"] >= 1
        assert result["duplicates_dropped"] >= 1
        assert result["dlq_count"] >= 1
        assert result["bronze_uri"] is not None

        lag = get_kafka_topic_lag(group_id=f"test-group-{uniq}")
        assert len(lag) >= 3

        med = await materialize_medallion_foundation(session)
        assert med["bronze_rows"] >= 23000
        assert med["gold_rows"] >= 100
        assert len(list_medallion_objects("gold", "marts/")) >= 1
