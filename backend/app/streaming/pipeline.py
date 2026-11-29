"""
Real Apache Kafka (KRaft) Producer, Consumer, Deduplication, DLQ, and
MinIO Bronze/Silver/Gold Medallion Pipeline.
"""
import json
import logging
import uuid
from datetime import date, datetime, timezone
from typing import Any

import jsonschema
import pandas as pd
from confluent_kafka import Consumer, KafkaException, Producer, TopicPartition
from confluent_kafka.admin import AdminClient, NewTopic
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.lakehouse.storage import ensure_medallion_buckets, write_parquet_to_layer
from app.models import CustomerEvent, Product, Sale, Store
from app.models.observability import (
    DataLineage,
    DataQualityCheck,
    DeadLetterEvent,
    PipelineRun,
)
from app.streaming.registry import register_schemas, validate_against_registry

logger = logging.getLogger(__name__)

CUSTOMER_TOPIC = "stockali.customer.events"
INVENTORY_TOPIC = "stockali.inventory.events"
DLQ_TOPIC = "stockali.events.dlq"


def ensure_topics() -> list[str]:
    """Create Kafka topics if they do not exist."""
    admin = AdminClient({"bootstrap.servers": settings.kafka_bootstrap_servers})
    existing = set(admin.list_topics(timeout=10).topics.keys())
    to_create = [
        NewTopic(t, num_partitions=3, replication_factor=1)
        for t in (CUSTOMER_TOPIC, INVENTORY_TOPIC, DLQ_TOPIC)
        if t not in existing
    ]
    if to_create:
        futures = admin.create_topics(to_create)
        for t, fut in futures.items():
            try:
                fut.result()
                logger.info("Created Kafka topic: %s", t)
            except Exception as exc:
                logger.warning("Topic create %s: %s", t, exc)
    return [CUSTOMER_TOPIC, INVENTORY_TOPIC, DLQ_TOPIC]


def publish_events(
    events: list[dict[str, Any]],
    topic: str = CUSTOMER_TOPIC,
    artifact_id: str = "customer-event-v1",
    validate_before_send: bool = True,
) -> list[dict[str, Any]]:
    """
    Publish events to Apache Kafka with idempotence enabled.
    When validate_before_send=True, validates each payload against Apicurio Registry first.
    """
    ensure_topics()
    if validate_before_send:
        register_schemas()

    producer = Producer(
        {
            "bootstrap.servers": settings.kafka_bootstrap_servers,
            "enable.idempotence": True,
            "acks": "all",
        }
    )

    receipts: list[dict[str, Any]] = []

    def _on_delivery(err, msg):
        if err is not None:
            raise KafkaException(err)
        receipts.append(
            {
                "topic": msg.topic(),
                "partition": msg.partition(),
                "offset": msg.offset(),
                "key": msg.key().decode("utf-8") if msg.key() else None,
            }
        )

    for ev in events:
        if validate_before_send:
            validate_against_registry(artifact_id, ev)
        key = str(ev.get("event_id") or uuid.uuid4())
        producer.produce(
            topic=topic,
            key=key.encode("utf-8"),
            value=json.dumps(ev).encode("utf-8"),
            callback=_on_delivery,
        )

    remaining = producer.flush(timeout=15)
    if remaining > 0:
        raise TimeoutError(f"{remaining} Kafka messages were not delivered within timeout")
    return receipts


async def consume_and_persist_events(
    session: AsyncSession,
    topic: str = CUSTOMER_TOPIC,
    artifact_id: str = "customer-event-v1",
    group_id: str = "stockali-bronze-consumer",
    max_messages: int = 200,
    timeout_s: float = 5.0,
) -> dict[str, Any]:
    """
    Consume events from Kafka (manual commit), validate against Apicurio schema,
    deduplicate, write valid events to MinIO Bronze Parquet + PostgreSQL,
    route invalid payloads to Kafka DLQ + dead_letter_events, and record lineage & DQ.
    """
    ensure_topics()
    register_schemas()
    ensure_medallion_buckets()

    run = PipelineRun(
        id=uuid.uuid4(),
        pipeline_name="kafka_customer_events_to_bronze",
        stage="streaming",
        status="running",
    )
    session.add(run)
    await session.flush()

    consumer = Consumer(
        {
            "bootstrap.servers": settings.kafka_bootstrap_servers,
            "group.id": group_id,
            "auto.offset.reset": "earliest",
            "enable.auto.commit": False,
        }
    )
    dlq_producer = Producer({"bootstrap.servers": settings.kafka_bootstrap_servers})

    raw_messages = []
    try:
        consumer.subscribe([topic])
        idle_polls = 0
        max_wait_loops = 20
        loops = 0
        while len(raw_messages) < max_messages and loops < max_wait_loops:
            loops += 1
            msg = consumer.poll(timeout=1.0)
            if msg is None:
                # Only count idle polls after partition assignment completes
                if consumer.assignment():
                    idle_polls += 1
                if idle_polls >= 4:
                    break
                continue
            if msg.error():
                raise KafkaException(msg.error())
            idle_polls = 0
            raw_messages.append(msg)

        records_in = len(raw_messages)
        valid_rows: list[dict[str, Any]] = []
        dlq_count = 0
        duplicates_dropped = 0
        seen_keys: set[tuple[str, str, str, str]] = set()

        for msg in raw_messages:
            raw_val = msg.value().decode("utf-8", errors="replace")
            ev_key = msg.key().decode("utf-8") if msg.key() else None
            try:
                payload = json.loads(raw_val)
                validate_against_registry(artifact_id, payload)

                dedup_key = (
                    payload["session_id"],
                    payload["product_id"],
                    payload["event_type"],
                    payload["event_date"],
                )
                if dedup_key in seen_keys:
                    duplicates_dropped += 1
                    continue

                # Check DB for existing event on same (session, product, type, date)
                ev_date_obj = date.fromisoformat(payload["event_date"])
                prod_uuid = uuid.UUID(payload["product_id"])
                store_uuid = uuid.UUID(payload["store_id"]) if payload.get("store_id") else None

                existing = (
                    await session.execute(
                        select(CustomerEvent.id).where(
                            CustomerEvent.session_id == payload["session_id"],
                            CustomerEvent.product_id == prod_uuid,
                            CustomerEvent.event_type == payload["event_type"],
                            CustomerEvent.event_date == ev_date_obj,
                        )
                    )
                ).scalar_one_or_none()
                if existing is not None:
                    duplicates_dropped += 1
                    seen_keys.add(dedup_key)
                    continue

                seen_keys.add(dedup_key)
                valid_rows.append(
                    {
                        "event_id": payload["event_id"],
                        "store_id": str(store_uuid) if store_uuid else None,
                        "product_id": str(prod_uuid),
                        "session_id": payload["session_id"],
                        "event_type": payload["event_type"],
                        "event_date": payload["event_date"],
                        "is_synthetic": bool(payload["is_synthetic"]),
                        "kafka_partition": msg.partition(),
                        "kafka_offset": msg.offset(),
                    }
                )
                session.add(
                    CustomerEvent(
                        id=uuid.uuid4(),
                        store_id=store_uuid,
                        product_id=prod_uuid,
                        session_id=payload["session_id"],
                        event_type=payload["event_type"],
                        event_date=ev_date_obj,
                        is_bot_suspected=False,
                        is_deduplicated=True,
                        is_synthetic=bool(payload["is_synthetic"]),
                    )
                )
            except (json.JSONDecodeError, jsonschema.ValidationError, ValueError, KeyError) as exc:
                dlq_count += 1
                err_msg = str(exc)[:500]
                dlq_producer.produce(
                    topic=DLQ_TOPIC,
                    key=(ev_key or "invalid").encode("utf-8"),
                    value=raw_val.encode("utf-8"),
                )
                session.add(
                    DeadLetterEvent(
                        id=uuid.uuid4(),
                        topic=msg.topic(),
                        partition=msg.partition(),
                        offset=msg.offset(),
                        event_key=ev_key,
                        raw_payload=raw_val,
                        error_reason=err_msg,
                        schema_version=artifact_id,
                        replayed=False,
                    )
                )

        dlq_producer.flush(timeout=10)

        bronze_uri = None
        if valid_rows:
            df_bronze = pd.DataFrame(valid_rows)
            today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
            bronze_key = f"events/date={today_str}/batch_{run.id}.parquet"
            bronze_uri = write_parquet_to_layer("bronze", bronze_key, df_bronze)
            session.add(
                DataLineage(
                    id=uuid.uuid4(),
                    run_id=run.id,
                    source_uri=f"kafka://{topic}",
                    target_uri=bronze_uri,
                    layer_from="kafka",
                    layer_to="bronze",
                    record_count=len(valid_rows),
                )
            )

        # Data quality checks
        validity_rate = ((records_in - dlq_count) / records_in) if records_in > 0 else 1.0
        session.add(
            DataQualityCheck(
                id=uuid.uuid4(),
                run_id=run.id,
                check_name="apicurio_schema_validity_rate",
                dataset=topic,
                layer="bronze",
                passed=True,
                metric_value=round(validity_rate, 4),
                threshold=0.0,
                details=f"{records_in - dlq_count}/{records_in} valid; {dlq_count} routed to DLQ.",
            )
        )

        run.status = "success"
        run.records_in = records_in
        run.records_out = len(valid_rows)
        run.duplicates_dropped = duplicates_dropped
        run.dlq_count = dlq_count
        run.finished_at = datetime.now(timezone.utc)
        run.metadata_json = json.dumps({"bronze_uri": bronze_uri, "group_id": group_id})

        await session.commit()

        if raw_messages:
            consumer.commit(asynchronous=False)

        return {
            "run_id": str(run.id),
            "records_in": records_in,
            "records_out": len(valid_rows),
            "duplicates_dropped": duplicates_dropped,
            "dlq_count": dlq_count,
            "bronze_uri": bronze_uri,
        }
    except Exception as exc:
        run.status = "failed"
        run.error_message = str(exc)[:1000]
        run.finished_at = datetime.now(timezone.utc)
        await session.commit()
        raise
    finally:
        consumer.close()


async def materialize_medallion_foundation(session: AsyncSession) -> dict[str, Any]:
    """
    Build reproducible Bronze -> Silver -> Gold Parquet foundation in MinIO
    from existing PostgreSQL operational tables with full lineage & DQ checks.
    """
    ensure_medallion_buckets()
    run = PipelineRun(
        id=uuid.uuid4(),
        pipeline_name="medallion_foundation_sync",
        stage="gold",
        status="running",
    )
    session.add(run)
    await session.flush()

    sales_rows = (
        await session.execute(
            select(
                Sale.store_id,
                Sale.product_id,
                Sale.sale_date,
                Sale.units_sold,
                Sale.revenue,
                Sale.price,
                Sale.is_promo,
                Sale.is_synthetic,
            )
        )
    ).all()
    df_sales = pd.DataFrame(
        sales_rows,
        columns=[
            "store_id",
            "product_id",
            "sale_date",
            "units_sold",
            "revenue",
            "price",
            "is_promo",
            "is_synthetic",
        ],
    )
    for col in ("store_id", "product_id"):
        df_sales[col] = df_sales[col].astype(str)
    df_sales["sale_date"] = df_sales["sale_date"].astype(str)
    df_sales["revenue"] = df_sales["revenue"].astype(float)
    df_sales["price"] = df_sales["price"].astype(float)

    bronze_uri = write_parquet_to_layer("bronze", "sales/synthetic_sales_raw.parquet", df_sales)

    # Silver: validated, non-negative units, typed
    df_silver = df_sales[df_sales["units_sold"] >= 0].drop_duplicates(
        subset=["store_id", "product_id", "sale_date"]
    )
    silver_uri = write_parquet_to_layer("silver", "sales/synthetic_sales_clean.parquet", df_silver)

    # Gold: store-category daily revenue & units mart
    prod_rows = (await session.execute(select(Product.id, Product.category))).all()
    prod_df = pd.DataFrame(prod_rows, columns=["product_id", "category"])
    prod_df["product_id"] = prod_df["product_id"].astype(str)

    store_rows = (await session.execute(select(Store.id, Store.name, Store.region))).all()
    store_df = pd.DataFrame(store_rows, columns=["store_id", "store_name", "region"])
    store_df["store_id"] = store_df["store_id"].astype(str)

    df_gold = (
        df_silver.merge(prod_df, on="product_id", how="left")
        .merge(store_df, on="store_id", how="left")
        .groupby(["store_id", "store_name", "region", "category", "sale_date"], as_index=False)
        .agg(total_units=("units_sold", "sum"), total_revenue=("revenue", "sum"))
    )
    gold_uri = write_parquet_to_layer("gold", "marts/store_category_daily.parquet", df_gold)

    session.add_all(
        [
            DataLineage(
                id=uuid.uuid4(),
                run_id=run.id,
                source_uri="postgres://sales",
                target_uri=bronze_uri,
                layer_from="postgres",
                layer_to="bronze",
                record_count=len(df_sales),
            ),
            DataLineage(
                id=uuid.uuid4(),
                run_id=run.id,
                source_uri=bronze_uri,
                target_uri=silver_uri,
                layer_from="bronze",
                layer_to="silver",
                record_count=len(df_silver),
            ),
            DataLineage(
                id=uuid.uuid4(),
                run_id=run.id,
                source_uri=silver_uri,
                target_uri=gold_uri,
                layer_from="silver",
                layer_to="gold",
                record_count=len(df_gold),
            ),
            DataQualityCheck(
                id=uuid.uuid4(),
                run_id=run.id,
                check_name="non_negative_units_sold",
                dataset="sales",
                layer="silver",
                passed=bool((df_silver["units_sold"] >= 0).all()),
                metric_value=float(len(df_silver)),
                threshold=float(len(df_sales)),
                details="Verified 0 negative sales rows in Silver layer.",
            ),
        ]
    )

    run.status = "success"
    run.records_in = len(df_sales)
    run.records_out = len(df_gold)
    run.duplicates_dropped = len(df_sales) - len(df_silver)
    run.finished_at = datetime.now(timezone.utc)
    await session.commit()

    return {
        "run_id": str(run.id),
        "bronze_uri": bronze_uri,
        "silver_uri": silver_uri,
        "gold_uri": gold_uri,
        "bronze_rows": len(df_sales),
        "silver_rows": len(df_silver),
        "gold_rows": len(df_gold),
    }


def get_kafka_topic_lag(group_id: str = "stockali-bronze-consumer") -> list[dict[str, Any]]:
    """Query real Kafka high-watermarks and committed consumer offsets."""
    consumer = Consumer(
        {
            "bootstrap.servers": settings.kafka_bootstrap_servers,
            "group.id": group_id,
        }
    )
    try:
        meta = consumer.list_topics(timeout=5)
        out = []
        for tname in (CUSTOMER_TOPIC, INVENTORY_TOPIC, DLQ_TOPIC):
            if tname not in meta.topics:
                continue
            parts = [TopicPartition(tname, p) for p in meta.topics[tname].partitions.keys()]
            committed = consumer.committed(parts, timeout=5)
            for tp in committed:
                low, high = consumer.get_watermark_offsets(tp, timeout=5)
                comm_off = tp.offset if tp.offset >= 0 else 0
                out.append(
                    {
                        "topic": tname,
                        "partition": tp.partition,
                        "low_watermark": low,
                        "high_watermark": high,
                        "committed_offset": comm_off,
                        "lag": max(0, high - comm_off),
                    }
                )
        return out
    finally:
        consumer.close()
