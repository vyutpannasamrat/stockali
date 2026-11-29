"""V3 Data Engineering Observatory API endpoints."""
import uuid
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import require_roles
from app.lakehouse.storage import list_medallion_objects
from app.models import Product, Store, User
from app.models.observability import (
    DataLineage,
    DataQualityCheck,
    DeadLetterEvent,
    PipelineRun,
)
from app.streaming.pipeline import (
    consume_and_persist_events,
    get_kafka_topic_lag,
    materialize_medallion_foundation,
    publish_events,
)
from app.streaming.registry import list_registered_artifacts

router = APIRouter()


@router.get("/status")
async def get_observability_status(db: AsyncSession = Depends(get_db)):
    """Return live MinIO, Kafka, Apicurio Registry, PipelineRun, DQ, Lineage, and DLQ status."""
    # MinIO check
    minio_status: dict = {"connected": False, "buckets": {}}
    try:
        for b in ("bronze", "silver", "gold"):
            objs = list_medallion_objects(b)
            minio_status["buckets"][b] = {
                "object_count": len(objs),
                "total_bytes": sum(o["size_bytes"] for o in objs),
                "sample_keys": [o["key"] for o in objs[:5]],
            }
        minio_status["connected"] = True
    except Exception as exc:
        minio_status["error"] = str(exc)

    # Kafka check
    kafka_status: dict = {"connected": False, "partitions": []}
    try:
        kafka_status["partitions"] = get_kafka_topic_lag()
        kafka_status["connected"] = True
    except Exception as exc:
        kafka_status["error"] = str(exc)

    # Apicurio check
    apicurio_status: dict = {"connected": False, "artifacts": []}
    try:
        apicurio_status["artifacts"] = list_registered_artifacts()
        apicurio_status["connected"] = True
    except Exception as exc:
        apicurio_status["error"] = str(exc)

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

    return {
        "minio": minio_status,
        "kafka": kafka_status,
        "apicurio": apicurio_status,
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


@router.post("/medallion/sync")
async def sync_medallion_foundation(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("retailer", "admin")),
):
    """Materialize Bronze -> Silver -> Gold Parquet foundation in MinIO."""
    return await materialize_medallion_foundation(db)


@router.post("/streaming/test-cycle")
async def run_streaming_test_cycle(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("retailer", "admin")),
):
    """Publish a live synthetic event to Kafka, consume it, and persist to MinIO Bronze + Postgres."""
    store = (await db.execute(select(Store).limit(1))).scalar_one_or_none()
    prod = (await db.execute(select(Product).limit(1))).scalar_one_or_none()
    if not store or not prod:
        raise HTTPException(status_code=400, detail="Seed database first")

    ev_id = str(uuid.uuid4())
    ev = {
        "event_id": ev_id,
        "store_id": str(store.id),
        "product_id": str(prod.id),
        "session_id": f"kafka_live_{ev_id[:8]}",
        "event_type": "oos_search",
        "event_date": date.today().isoformat(),
        "is_synthetic": True,
        "schema_version": "1.0.0",
    }
    receipts = publish_events([ev])
    consumed = await consume_and_persist_events(db, max_messages=50)
    return {"published": receipts, "consumed": consumed}
