"""V3 Data Engineering Observatory & Outbox API endpoints."""
from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import require_roles
from app.lakehouse.reconciliation import reconcile_spark_outputs
from app.lakehouse.storage import GOLD_BUCKET, MEDALLION_BUCKETS, SILVER_BUCKET, list_medallion_objects
from app.models import User
from app.models.observability import (
    DataLineage,
    DataQualityCheck,
    DeadLetterEvent,
    OutboxEvent,
    PipelineRun,
)
from app.streaming.outbox import flush_outbox
from app.streaming.pipeline import (
    consume_and_persist_events,
    get_kafka_topic_lag,
    run_medallion_pipeline,
)
from app.streaming.registry import list_registered_artifacts
from app.streaming.scheduler import get_scheduler_status, run_scheduled_pipeline

router = APIRouter()


@router.get("/status")
async def get_observability_status(db: AsyncSession = Depends(get_db)):
    """Return live MinIO, Kafka, Apicurio Registry, Outbox, PipelineRun, DQ, Lineage, and DLQ status."""
    minio_status: dict = {"connected": False, "buckets": {}}
    try:
        for b in MEDALLION_BUCKETS:
            objs = list_medallion_objects(b)
            minio_status["buckets"][b] = {
                "object_count": len(objs),
                "total_bytes": sum(o["size_bytes"] for o in objs),
                "sample_keys": [o["key"] for o in objs[:6]],
            }
        minio_status["connected"] = True
    except Exception as exc:
        minio_status["error"] = str(exc)

    kafka_status: dict = {"connected": False, "partitions": []}
    try:
        kafka_status["partitions"] = get_kafka_topic_lag()
        kafka_status["connected"] = True
    except Exception as exc:
        kafka_status["error"] = str(exc)

    apicurio_status: dict = {"connected": False, "artifacts": []}
    try:
        apicurio_status["artifacts"] = list_registered_artifacts()
        apicurio_status["connected"] = True
    except Exception as exc:
        apicurio_status["error"] = str(exc)

    outbox_rows = (
        await db.execute(select(OutboxEvent.status, func.count(OutboxEvent.id)).group_by(OutboxEvent.status))
    ).all()
    outbox_counts = {s: int(c) for s, c in outbox_rows}

    runs = (
        await db.execute(select(PipelineRun).order_by(PipelineRun.started_at.desc()).limit(15))
    ).scalars().all()
    dq_checks = (
        await db.execute(
            select(DataQualityCheck).order_by(DataQualityCheck.checked_at.desc()).limit(15)
        )
    ).scalars().all()
    lineage = (
        await db.execute(select(DataLineage).order_by(DataLineage.recorded_at.desc()).limit(15))
    ).scalars().all()
    dlq_count = (await db.execute(select(func.count(DeadLetterEvent.id)))).scalar_one()

    spark_runs = [r for r in runs if r.pipeline_name.startswith("spark_")]
    spark_streaming_lag: list[dict] = []
    try:
        spark_streaming_lag = get_kafka_topic_lag(group_id="stockali-spark-streaming")
    except Exception:
        spark_streaming_lag = []

    spark_status = {
        "engine": "apache-spark-4.3.0",
        "recent_runs_count": len(spark_runs),
        "latest_run_status": spark_runs[0].status if spark_runs else "not_run_yet",
        "streaming_consumer_group": "stockali-spark-streaming",
        "streaming_partitions": len(spark_streaming_lag),
        "silver_batch_objects": len(minio_status["buckets"].get(SILVER_BUCKET, {}).get("sample_keys", [])),
        "gold_spark_objects": len(list_medallion_objects(GOLD_BUCKET, prefix="spark/")) if minio_status["connected"] else 0,
    }

    return {
        "minio": minio_status,
        "kafka": kafka_status,
        "apicurio": apicurio_status,
        "spark": spark_status,
        "scheduler": get_scheduler_status(),
        "outbox": outbox_counts,
        "dlq_total": dlq_count,
        "recent_runs": [
            {
                "id": str(r.id),
                "pipeline_name": r.pipeline_name,
                "stage": r.stage,
                "status": r.status,
                "records_in": r.records_in,
                "records_out": r.records_out,
                "duplicates_dropped": r.duplicates_dropped,
                "dlq_count": r.dlq_count,
                "started_at": r.started_at.isoformat(),
                "finished_at": r.finished_at.isoformat() if r.finished_at else None,
            }
            for r in runs
        ],
        "data_quality_checks": [
            {
                "id": str(d.id),
                "check_name": d.check_name,
                "dataset": d.dataset,
                "layer": d.layer,
                "passed": d.passed,
                "metric_value": d.metric_value,
                "details": d.details,
                "checked_at": d.checked_at.isoformat(),
            }
            for d in dq_checks
        ],
        "lineage": [
            {
                "id": str(l.id),
                "source_uri": l.source_uri,
                "target_uri": l.target_uri,
                "layer_from": l.layer_from,
                "layer_to": l.layer_to,
                "record_count": l.record_count,
            }
            for l in lineage
        ],
    }


@router.post("/outbox/flush")
async def trigger_outbox_flush(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("retailer", "admin")),
):
    """Flush pending/failed transactional outbox events to Apache Kafka."""
    return await flush_outbox(db, limit=200)


@router.post("/medallion/run")
async def trigger_medallion_pipeline(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("retailer", "admin")),
):
    """Consume Kafka domain events to Bronze and run Bronze -> Silver -> Gold Parquet pipeline."""
    consumed = await consume_and_persist_events(db, max_messages=300)
    medallion = await run_medallion_pipeline(db)
    return {"consumed": consumed, "medallion": medallion}


@router.get("/spark/reconciliation")
async def get_spark_reconciliation(db: AsyncSession = Depends(get_db)):
    """Reconcile Spark Silver/Gold outputs against PostgreSQL and Phase 1 Python Medallion."""
    return await reconcile_spark_outputs(db)


@router.post("/scheduler/run")
async def trigger_scheduled_pipeline(
    include_medallion: bool = True,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("retailer", "admin")),
):
    """Trigger an idempotent, overlap-protected Big Data pipeline cycle (Outbox -> Kafka -> Bronze -> Silver -> Gold)."""
    return await run_scheduled_pipeline(db, trigger="manual_api", include_medallion=include_medallion)
