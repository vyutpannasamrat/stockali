"""
Real Apache Kafka (KRaft) Producer, Multi-Topic Consumer, Deduplication, DLQ,
and MinIO Bronze -> Silver -> Gold Medallion Pipeline.
"""
import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any

import jsonschema
import pandas as pd
from confluent_kafka import Consumer, KafkaException, Producer, TopicPartition
from confluent_kafka.admin import AdminClient, NewTopic
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.lakehouse.storage import (
    BRONZE_BUCKET,
    GOLD_BUCKET,
    SILVER_BUCKET,
    ensure_medallion_buckets,
    read_all_parquet_in_prefix,
    write_parquet_to_layer,
)
from app.models import CustomerEvent, RestockRequest, Sale
from app.models.observability import (
    DataLineage,
    DataQualityCheck,
    DeadLetterEvent,
    PipelineRun,
)
from app.streaming.registry import (
    EVENT_TYPE_TO_ARTIFACT,
    register_schemas,
    validate_against_registry,
)

logger = logging.getLogger(__name__)

SALES_TOPIC = "stockali.sales.events"
INVENTORY_TOPIC = "stockali.inventory.events"
CUSTOMER_TOPIC = "stockali.customer.events"
RESTOCK_TOPIC = "stockali.restock.events"
PICKUP_TOPIC = "stockali.pickup.events"
DLQ_TOPIC = "stockali.events.dlq"

DOMAIN_TOPICS = (
    SALES_TOPIC,
    INVENTORY_TOPIC,
    CUSTOMER_TOPIC,
    RESTOCK_TOPIC,
    PICKUP_TOPIC,
)
ALL_TOPICS = DOMAIN_TOPICS + (DLQ_TOPIC,)


def ensure_topics() -> list[str]:
    """Create all 5 domain topics + DLQ topic in Apache Kafka if missing."""
    admin = AdminClient({"bootstrap.servers": settings.kafka_bootstrap_servers})
    existing = set(admin.list_topics(timeout=10).topics.keys())
    to_create = [
        NewTopic(t, num_partitions=3, replication_factor=1)
        for t in ALL_TOPICS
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
    return list(ALL_TOPICS)


def publish_events(
    events: list[dict[str, Any]],
    topic: str = CUSTOMER_TOPIC,
    artifact_id: str | None = None,
    validate_before_send: bool = True,
) -> list[dict[str, Any]]:
    """
    Publish events to Apache Kafka with idempotence enabled and acks=all.
    Validates each payload against Apicurio Registry when validate_before_send=True.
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
            art = artifact_id or EVENT_TYPE_TO_ARTIFACT.get(ev.get("event_type", ""), "")
            if not art:
                raise ValueError(f"Unknown event_type for schema validation: {ev.get('event_type')}")
            validate_against_registry(art, ev)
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
    topics: list[str] | None = None,
    group_id: str = "stockali-bronze-consumer",
    max_messages: int = 300,
) -> dict[str, Any]:
    """
    Consume events from Kafka domain topics (manual commit), validate against Apicurio
    schemas, deduplicate by event_id, write Bronze Parquet partitioned by
    event_date and event_type into stockali-bronze, route invalid payloads to DLQ,
    and record PipelineRun + DataLineage + DataQualityCheck.
    """
    ensure_topics()
    register_schemas()
    ensure_medallion_buckets()

    target_topics = topics or list(DOMAIN_TOPICS)
    run = PipelineRun(
        id=uuid.uuid4(),
        pipeline_name="kafka_domain_events_to_bronze",
        stage="bronze",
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
        consumer.subscribe(target_topics)
        idle_polls = 0
        loops = 0
        while len(raw_messages) < max_messages and loops < (max_messages + 20):
            loops += 1
            msg = consumer.poll(timeout=1.0)
            if msg is None:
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
        ingestion_ts = datetime.now(timezone.utc).isoformat()
        valid_rows: list[dict[str, Any]] = []
        dlq_count = 0
        duplicates_dropped = 0

        # Load existing event_ids from Bronze to enforce cross-batch idempotency
        existing_bronze = read_all_parquet_in_prefix(BRONZE_BUCKET, "events/")
        seen_event_ids: set[str] = (
            set(existing_bronze["event_id"].astype(str).tolist())
            if not existing_bronze.empty and "event_id" in existing_bronze.columns
            else set()
        )

        for msg in raw_messages:
            raw_val = msg.value().decode("utf-8", errors="replace")
            ev_key = msg.key().decode("utf-8") if msg.key() else None
            try:
                envelope = json.loads(raw_val)
                ev_type = envelope.get("event_type", "")
                art_id = EVENT_TYPE_TO_ARTIFACT.get(ev_type)
                if not art_id:
                    raise ValueError(f"Unregistered event_type '{ev_type}'")
                validate_against_registry(art_id, envelope)

                ev_id = str(envelope["event_id"])
                if ev_id in seen_event_ids:
                    duplicates_dropped += 1
                    continue
                seen_event_ids.add(ev_id)

                ev_ts = str(envelope["event_timestamp"])
                ev_date = ev_ts[:10]
                valid_rows.append(
                    {
                        "event_id": ev_id,
                        "event_type": ev_type,
                        "event_timestamp": ev_ts,
                        "event_date": ev_date,
                        "ingestion_timestamp": ingestion_ts,
                        "store_id": envelope.get("store_id"),
                        "product_id": envelope.get("product_id"),
                        "event_source": envelope.get("event_source"),
                        "schema_version": envelope.get("schema_version"),
                        "source_metadata": json.dumps(
                            {
                                "topic": msg.topic(),
                                "partition": msg.partition(),
                                "offset": msg.offset(),
                            }
                        ),
                        "raw_payload": raw_val,
                    }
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
                        schema_version="unknown",
                        replayed=False,
                    )
                )

        dlq_producer.flush(timeout=10)

        bronze_uris: list[str] = []
        if valid_rows:
            df_bronze = pd.DataFrame(valid_rows)
            for (ev_date, ev_type), grp in df_bronze.groupby(["event_date", "event_type"]):
                safe_type = str(ev_type).replace(".", "_")
                key = f"events/event_date={ev_date}/event_type={safe_type}/batch_{run.id}.parquet"
                uri = write_parquet_to_layer(BRONZE_BUCKET, key, grp)
                bronze_uris.append(uri)
                session.add(
                    DataLineage(
                        id=uuid.uuid4(),
                        run_id=run.id,
                        source_uri=f"kafka://{'+'.join(target_topics)}",
                        target_uri=uri,
                        layer_from="kafka",
                        layer_to="bronze",
                        record_count=len(grp),
                    )
                )

        validity_rate = ((records_in - dlq_count) / records_in) if records_in > 0 else 1.0
        session.add(
            DataQualityCheck(
                id=uuid.uuid4(),
                run_id=run.id,
                check_name="apicurio_schema_validity_rate",
                dataset="stockali.domain.events",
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
        run.metadata_json = json.dumps({"bronze_uris": bronze_uris, "group_id": group_id})

        await session.commit()

        if raw_messages:
            consumer.commit(asynchronous=False)

        return {
            "run_id": str(run.id),
            "records_in": records_in,
            "records_out": len(valid_rows),
            "duplicates_dropped": duplicates_dropped,
            "dlq_count": dlq_count,
            "bronze_uris": bronze_uris,
        }
    except Exception as exc:
        await session.rollback()
        raise
    finally:
        consumer.close()


async def run_medallion_pipeline(session: AsyncSession) -> dict[str, Any]:
    """
    Reproducible Bronze -> Silver -> Gold Parquet pipeline in MinIO:
    1. Bronze: Historical operational sales snapshot + streamed Kafka events.
    2. Silver: Schema-validated, UTC-normalized, identifier-standardized, deduplicated.
    3. Gold: Idempotent analytical aggregates (never double-counted on reprocessing):
       - daily_sales_by_store_product.parquet
       - daily_inventory_changes_by_store_product.parquet
       - daily_oos_searches.parquet
       - daily_restock_requests.parquet
    """
    ensure_medallion_buckets()
    run = PipelineRun(
        id=uuid.uuid4(),
        pipeline_name="medallion_bronze_silver_gold",
        stage="gold",
        status="running",
    )
    session.add(run)
    await session.flush()

    # ── 1. Bronze: Historical sales + Streamed Kafka Events ───────────────────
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
    df_sales["store_id"] = df_sales["store_id"].astype(str)
    df_sales["product_id"] = df_sales["product_id"].astype(str)
    df_sales["sale_date"] = df_sales["sale_date"].astype(str)
    df_sales["revenue"] = df_sales["revenue"].astype(float)
    df_sales["price"] = df_sales["price"].astype(float)

    bronze_sales_uri = write_parquet_to_layer(
        BRONZE_BUCKET, "sales/operational_sales_raw.parquet", df_sales
    )

    # Read streamed Bronze events
    df_ev_bronze = read_all_parquet_in_prefix(BRONZE_BUCKET, "events/")

    # ── 2. Silver: Validate, normalize UTC timestamps, standardize IDs, dedup ─
    df_sales_silver = (
        df_sales[df_sales["units_sold"] >= 0]
        .drop_duplicates(subset=["store_id", "product_id", "sale_date"])
        .copy()
    )
    df_sales_silver["store_id"] = df_sales_silver["store_id"].str.lower().str.strip()
    df_sales_silver["product_id"] = df_sales_silver["product_id"].str.lower().str.strip()
    silver_sales_uri = write_parquet_to_layer(
        SILVER_BUCKET, "sales/clean_sales.parquet", df_sales_silver
    )

    silver_ev_count = 0
    silver_ev_dups = 0
    if not df_ev_bronze.empty:
        before_ev = len(df_ev_bronze)
        df_ev_clean = df_ev_bronze.drop_duplicates(subset=["event_id"]).copy()
        silver_ev_dups = before_ev - len(df_ev_clean)
        # Parse UTC timestamp & unpack payload fields
        df_ev_clean["event_timestamp_utc"] = pd.to_datetime(
            df_ev_clean["event_timestamp"], utc=True, errors="coerce"
        ).dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        df_ev_clean = df_ev_clean.dropna(subset=["event_timestamp_utc"])
        df_ev_clean["store_id"] = df_ev_clean["store_id"].fillna("").astype(str).str.lower()
        df_ev_clean["product_id"] = df_ev_clean["product_id"].fillna("").astype(str).str.lower()
        silver_ev_count = len(df_ev_clean)
        silver_ev_uri = write_parquet_to_layer(
            SILVER_BUCKET, "events/clean_events.parquet", df_ev_clean
        )
        session.add(
            DataLineage(
                id=uuid.uuid4(),
                run_id=run.id,
                source_uri=f"s3://{BRONZE_BUCKET}/events/",
                target_uri=silver_ev_uri,
                layer_from="bronze",
                layer_to="silver",
                record_count=silver_ev_count,
            )
        )
    else:
        df_ev_clean = pd.DataFrame()

    # ── 3. Gold: Idempotent Analytical Aggregates (overwrite key, no double count)
    gold_daily_sales = (
        df_sales_silver.groupby(["store_id", "product_id", "sale_date"], as_index=False)
        .agg(
            units_sold=("units_sold", "sum"),
            revenue=("revenue", "sum"),
            avg_price=("price", "mean"),
        )
    )
    gold_sales_uri = write_parquet_to_layer(
        GOLD_BUCKET, "aggregates/daily_sales_by_store_product.parquet", gold_daily_sales
    )

    # Daily inventory changes from Silver events
    if not df_ev_clean.empty and (df_ev_clean["event_type"] == "inventory.updated").any():
        inv_evs = df_ev_clean[df_ev_clean["event_type"] == "inventory.updated"].copy()
        inv_evs["delta"] = inv_evs["raw_payload"].apply(
            lambda x: int(json.loads(x)["payload"].get("quantity_delta", 0))
        )
        gold_inv = (
            inv_evs.groupby(["store_id", "product_id", "event_date"], as_index=False)
            .agg(net_stock_delta=("delta", "sum"), update_events=("event_id", "count"))
        )
    else:
        gold_inv = pd.DataFrame(
            columns=["store_id", "product_id", "event_date", "net_stock_delta", "update_events"]
        )
    gold_inv_uri = write_parquet_to_layer(
        GOLD_BUCKET, "aggregates/daily_inventory_changes_by_store_product.parquet", gold_inv
    )

    # Daily OOS searches (combining operational customer_events table cleanly without double counting)
    oos_rows = (
        await session.execute(
            select(
                CustomerEvent.store_id,
                CustomerEvent.product_id,
                CustomerEvent.event_date,
            ).where(
                CustomerEvent.event_type == "oos_search",
                CustomerEvent.is_bot_suspected.is_(False),
            )
        )
    ).all()
    if oos_rows:
        df_oos = pd.DataFrame(oos_rows, columns=["store_id", "product_id", "event_date"])
        df_oos["store_id"] = df_oos["store_id"].astype(str)
        df_oos["product_id"] = df_oos["product_id"].astype(str)
        df_oos["event_date"] = df_oos["event_date"].astype(str)
        gold_oos = (
            df_oos.groupby(["store_id", "product_id", "event_date"], as_index=False)
            .size()
            .rename(columns={"size": "oos_search_count"})
        )
    else:
        gold_oos = pd.DataFrame(columns=["store_id", "product_id", "event_date", "oos_search_count"])
    gold_oos_uri = write_parquet_to_layer(
        GOLD_BUCKET, "aggregates/daily_oos_searches.parquet", gold_oos
    )

    # Daily restock requests
    rr_rows = (
        await session.execute(
            select(
                RestockRequest.store_id,
                RestockRequest.product_id,
                RestockRequest.created_at,
            )
        )
    ).all()
    if rr_rows:
        df_rr = pd.DataFrame(rr_rows, columns=["store_id", "product_id", "created_at"])
        df_rr["store_id"] = df_rr["store_id"].astype(str)
        df_rr["product_id"] = df_rr["product_id"].astype(str)
        df_rr["request_date"] = pd.to_datetime(df_rr["created_at"], utc=True).dt.strftime("%Y-%m-%d")
        gold_rr = (
            df_rr.groupby(["store_id", "product_id", "request_date"], as_index=False)
            .size()
            .rename(columns={"size": "restock_request_count"})
        )
    else:
        gold_rr = pd.DataFrame(
            columns=["store_id", "product_id", "request_date", "restock_request_count"]
        )
    gold_rr_uri = write_parquet_to_layer(
        GOLD_BUCKET, "aggregates/daily_restock_requests.parquet", gold_rr
    )

    session.add_all(
        [
            DataLineage(
                id=uuid.uuid4(),
                run_id=run.id,
                source_uri="postgres://sales",
                target_uri=bronze_sales_uri,
                layer_from="postgres",
                layer_to="bronze",
                record_count=len(df_sales),
            ),
            DataLineage(
                id=uuid.uuid4(),
                run_id=run.id,
                source_uri=bronze_sales_uri,
                target_uri=silver_sales_uri,
                layer_from="bronze",
                layer_to="silver",
                record_count=len(df_sales_silver),
            ),
            DataLineage(
                id=uuid.uuid4(),
                run_id=run.id,
                source_uri=silver_sales_uri,
                target_uri=gold_sales_uri,
                layer_from="silver",
                layer_to="gold",
                record_count=len(gold_daily_sales),
            ),
            DataQualityCheck(
                id=uuid.uuid4(),
                run_id=run.id,
                check_name="silver_sales_non_negative",
                dataset="sales",
                layer="silver",
                passed=bool((df_sales_silver["units_sold"] >= 0).all()),
                metric_value=float(len(df_sales_silver)),
                threshold=float(len(df_sales)),
                details="Validated non-negative units_sold and deduplicated store/product/date.",
            ),
        ]
    )

    run.status = "success"
    run.records_in = len(df_sales) + (len(df_ev_bronze) if not df_ev_bronze.empty else 0)
    run.records_out = len(gold_daily_sales) + len(gold_inv) + len(gold_oos) + len(gold_rr)
    run.duplicates_dropped = (len(df_sales) - len(df_sales_silver)) + silver_ev_dups
    run.finished_at = datetime.now(timezone.utc)
    await session.commit()

    return {
        "run_id": str(run.id),
        "bronze_sales_rows": len(df_sales),
        "silver_sales_rows": len(df_sales_silver),
        "silver_event_rows": silver_ev_count,
        "gold_daily_sales_rows": len(gold_daily_sales),
        "gold_inventory_change_rows": len(gold_inv),
        "gold_oos_search_rows": len(gold_oos),
        "gold_restock_request_rows": len(gold_rr),
        "gold_uris": [gold_sales_uri, gold_inv_uri, gold_oos_uri, gold_rr_uri],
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
        for tname in ALL_TOPICS:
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
