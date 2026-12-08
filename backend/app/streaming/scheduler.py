"""Lightweight, idempotent pipeline scheduler & orchestrator for STOCKALI Big Data."""
import asyncio
import json
import logging
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.models.observability import PipelineRun
from app.streaming.automation import expire_stale_pickups, generate_scheduled_notifications
from app.streaming.outbox import flush_outbox
from app.streaming.pipeline import consume_and_persist_events, run_medallion_pipeline

logger = logging.getLogger(__name__)

_scheduler_lock = asyncio.Lock()
_scheduler_task: asyncio.Task | None = None
_last_triggered_at: datetime | None = None
_last_success_at: datetime | None = None
_last_failure_at: datetime | None = None
_last_error: str | None = None
_last_duration_ms: int | None = None
_last_status: str = "idle"


def get_scheduler_status() -> dict[str, Any]:
    """Return current lightweight scheduler configuration and runtime state."""
    next_run_at = None
    if settings.pipeline_scheduler_enabled and _last_triggered_at is not None:
        next_run_at = (
            _last_triggered_at + timedelta(seconds=settings.pipeline_scheduler_interval_seconds)
        ).isoformat()
    return {
        "enabled": settings.pipeline_scheduler_enabled,
        "interval_seconds": settings.pipeline_scheduler_interval_seconds,
        "is_running": _scheduler_lock.locked(),
        "lock_scope": "process_local_single_worker",
        "last_status": _last_status,
        "last_triggered_at": _last_triggered_at.isoformat() if _last_triggered_at else None,
        "last_success_at": _last_success_at.isoformat() if _last_success_at else None,
        "last_failure_at": _last_failure_at.isoformat() if _last_failure_at else None,
        "last_error": _last_error,
        "last_duration_ms": _last_duration_ms,
        "next_run_at": next_run_at,
        "spark_command": "docker exec stockali_spark python3 /opt/spark-jobs/batch_analytics.py",
    }


async def run_scheduled_pipeline(
    db: AsyncSession,
    trigger: str = "manual_api",
    include_medallion: bool = True,
) -> dict[str, Any]:
    """
    Execute an idempotent Big Data pipeline cycle:
    1. Flush pending/failed transactional outbox events to Kafka (Apicurio-validated).
    2. Consume Kafka domain topics to MinIO Bronze Parquet (with event_id deduplication).
    3. Optionally run Bronze -> Silver -> Gold Medallion aggregation.
    Protected by an overlap lock so concurrent triggers skip cleanly.
    """
    global _last_triggered_at, _last_success_at, _last_failure_at, _last_error, _last_duration_ms, _last_status

    if _scheduler_lock.locked():
        return {
            "status": "skipped_overlap",
            "reason": "A scheduled pipeline cycle is already running.",
            "trigger": trigger,
        }

    async with _scheduler_lock:
        started_at = datetime.now(timezone.utc)
        _last_triggered_at = started_at
        _last_status = "running"

        run_row = PipelineRun(
            pipeline_name="scheduled_pipeline_cycle",
            stage="orchestrator",
            status="running",
            records_in=0,
            records_out=0,
            duplicates_dropped=0,
            dlq_count=0,
            metadata_json=json.dumps({"trigger": trigger, "include_medallion": include_medallion}),
            started_at=started_at,
        )
        db.add(run_row)
        await db.commit()
        await db.refresh(run_row)

        try:
            outbox_res = await flush_outbox(db, limit=200)
            consumed_res = await consume_and_persist_events(db, max_messages=300)
            expiry_res = await expire_stale_pickups(db)
            notif_res = await generate_scheduled_notifications(db)
            medallion_res: dict[str, Any] = {}
            if include_medallion:
                medallion_res = await run_medallion_pipeline(db)

            finished_at = datetime.now(timezone.utc)
            duration_ms = int((finished_at - started_at).total_seconds() * 1000)

            records_in = int(outbox_res.get("published", 0)) + int(consumed_res.get("consumed", 0))
            records_out = int(consumed_res.get("bronze_written", 0)) + int(
                medallion_res.get("gold_daily_sales_rows", 0)
            )
            dups = int(consumed_res.get("duplicates_dropped", 0))
            dlq = int(consumed_res.get("dlq_routed", 0))

            run_row.status = "succeeded"
            run_row.records_in = records_in
            run_row.records_out = records_out
            run_row.duplicates_dropped = dups
            run_row.dlq_count = dlq
            run_row.finished_at = finished_at
            run_row.metadata_json = json.dumps(
                {
                    "trigger": trigger,
                    "include_medallion": include_medallion,
                    "duration_ms": duration_ms,
                    "outbox": outbox_res,
                    "consumed": consumed_res,
                    "expiry": expiry_res,
                    "notifications": notif_res,
                    "medallion": medallion_res,
                }
            )
            await db.commit()
            _last_status = "succeeded"
            _last_success_at = finished_at
            _last_error = None
            _last_duration_ms = duration_ms

            return {
                "run_id": str(run_row.id),
                "status": "succeeded",
                "trigger": trigger,
                "started_at": started_at.isoformat(),
                "finished_at": finished_at.isoformat(),
                "duration_ms": duration_ms,
                "outbox": outbox_res,
                "consumed": consumed_res,
                "medallion": medallion_res,
            }
        except Exception as exc:
            finished_at = datetime.now(timezone.utc)
            run_row.status = "failed"
            run_row.error_message = str(exc)[:1000]
            run_row.finished_at = finished_at
            await db.commit()
            _last_status = "failed"
            _last_failure_at = finished_at
            _last_error = str(exc)[:500]
            _last_duration_ms = int((finished_at - started_at).total_seconds() * 1000)
            logger.exception("Scheduled pipeline cycle failed")
            return {
                "run_id": str(run_row.id),
                "status": "failed",
                "trigger": trigger,
                "error": str(exc),
                "started_at": started_at.isoformat(),
                "finished_at": finished_at.isoformat(),
            }


async def _scheduler_loop() -> None:
    """Periodic asyncio loop when PIPELINE_SCHEDULER_ENABLED=true."""
    interval = max(60, settings.pipeline_scheduler_interval_seconds)
    logger.info("Pipeline background scheduler started (interval=%ss)", interval)
    while True:
        try:
            await asyncio.sleep(interval)
            async with AsyncSessionLocal() as db:
                await run_scheduled_pipeline(db, trigger="cron_interval", include_medallion=True)
        except asyncio.CancelledError:
            logger.info("Pipeline background scheduler cancelled")
            break
        except Exception:
            logger.exception("Unhandled error in background pipeline scheduler")


def start_background_scheduler() -> None:
    """Start background scheduler task if enabled in settings."""
    global _scheduler_task
    if not settings.pipeline_scheduler_enabled:
        return
    if _scheduler_task is None or _scheduler_task.done():
        _scheduler_task = asyncio.create_task(_scheduler_loop())


async def stop_background_scheduler() -> None:
    """Gracefully stop background scheduler task on shutdown."""
    global _scheduler_task
    if _scheduler_task is not None and not _scheduler_task.done():
        _scheduler_task.cancel()
        try:
            await _scheduler_task
        except asyncio.CancelledError:
            pass
    _scheduler_task = None
