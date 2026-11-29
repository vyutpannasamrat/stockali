"""Transactional Outbox helpers & reliable Kafka relay."""
import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.models.observability import OutboxEvent
from app.streaming.registry import validate_against_registry

logger = logging.getLogger(__name__)


def build_event_envelope(
    event_type: str,
    store_id: str | uuid.UUID | None,
    product_id: str | uuid.UUID | None,
    payload: dict[str, Any],
    event_source: str = "stockali-api",
    schema_version: str = "1.0.0",
    event_id: str | None = None,
) -> dict[str, Any]:
    """Construct canonical STOCKALI event envelope."""
    return {
        "event_id": event_id or str(uuid.uuid4()),
        "event_type": event_type,
        "event_timestamp": datetime.now(timezone.utc).isoformat(),
        "store_id": str(store_id) if store_id else None,
        "product_id": str(product_id) if product_id else None,
        "event_source": event_source,
        "schema_version": schema_version,
        "payload": payload,
    }


def enqueue_outbox_event(
    session: AsyncSession,
    topic: str,
    artifact_id: str,
    event_type: str,
    aggregate_type: str,
    aggregate_id: str,
    store_id: str | uuid.UUID | None,
    product_id: str | uuid.UUID | None,
    payload: dict[str, Any],
    event_source: str = "stockali-api",
) -> OutboxEvent:
    """
    Add an OutboxEvent to the current DB transaction (must be committed atomically
    with the business entity write).
    """
    envelope = build_event_envelope(
        event_type=event_type,
        store_id=store_id,
        product_id=product_id,
        payload=payload,
        event_source=event_source,
    )
    row = OutboxEvent(
        id=uuid.uuid4(),
        event_id=envelope["event_id"],
        topic=topic,
        artifact_id=artifact_id,
        event_type=event_type,
        aggregate_type=aggregate_type,
        aggregate_id=str(aggregate_id),
        payload_json=json.dumps(envelope),
        status="pending",
        retry_count=0,
    )
    session.add(row)
    return row


async def flush_outbox(session: AsyncSession, limit: int = 100) -> dict[str, int]:
    """
    Publish pending/failed outbox events to Apache Kafka after Apicurio schema validation.
    Failed deliveries are retained with incremented retry_count and error details for recovery.
    """
    from app.streaming.pipeline import publish_events

    stmt = (
        select(OutboxEvent)
        .where(OutboxEvent.status.in_(["pending", "failed"]), OutboxEvent.retry_count < 10)
        .order_by(OutboxEvent.created_at.asc())
        .limit(limit)
    )
    rows = (await session.execute(stmt)).scalars().all()
    published = 0
    failed = 0

    for row in rows:
        try:
            envelope = json.loads(row.payload_json)
            validate_against_registry(row.artifact_id, envelope)
            publish_events(
                [envelope],
                topic=row.topic,
                artifact_id=row.artifact_id,
                validate_before_send=False,  # already validated above
            )
            row.status = "published"
            row.published_at = datetime.now(timezone.utc)
            row.last_error = None
            published += 1
        except Exception as exc:
            row.status = "failed"
            row.retry_count += 1
            row.last_error = str(exc)[:500]
            failed += 1
            logger.warning(
                "Outbox delivery failed for event_id=%s (retry=%d): %s",
                row.event_id,
                row.retry_count,
                exc,
            )

    if rows:
        await session.commit()
    return {"attempted": len(rows), "published": published, "failed": failed}


async def try_flush_outbox_background() -> None:
    """Best-effort async outbox flush (never breaks API response if Kafka is offline)."""
    try:
        async with AsyncSessionLocal() as session:
            await flush_outbox(session, limit=50)
    except Exception as exc:
        logger.debug("Background outbox flush skipped: %s", exc)
