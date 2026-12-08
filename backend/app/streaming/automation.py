"""Automated pickup expiration (B2B-N-13) and scheduled retail intelligence notifications."""
from __future__ import annotations

import json
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import CustomerEvent, Product, Store, StoreProduct
from app.models.platform_v3 import (
    AuditLog,
    CustomRestockCategory,
    InventoryBatch,
    Notification,
    PickupRequest,
    PickupRequestItem,
)

DEFAULT_PICKUP_HOLD_HOURS = 4


async def expire_stale_pickups(db: AsyncSession, now: datetime | None = None) -> dict[str, Any]:
    """
    Idempotently expire unpaid/unclaimed pickup requests past their hold window,
    releasing reserved stock with row-level locking and emitting customer + retailer notifications.
    """
    ref_now = now or datetime.now(timezone.utc)
    default_cutoff = ref_now - timedelta(hours=DEFAULT_PICKUP_HOLD_HOURS)

    stale_rows = (
        await db.execute(
            select(PickupRequest)
            .where(PickupRequest.status.in_(["submitted", "accepted", "packing"]))
            .where(
                ((PickupRequest.expires_at.isnot(None)) & (PickupRequest.expires_at <= ref_now))
                | ((PickupRequest.expires_at.is_(None)) & (PickupRequest.created_at <= default_cutoff))
            )
        )
    ).scalars().all()

    expired_count = 0
    released_units = 0

    for pk in stale_rows:
        if pk.stock_reserved and not pk.stock_released:
            items = (
                await db.execute(
                    select(PickupRequestItem).where(PickupRequestItem.pickup_request_id == pk.id)
                )
            ).scalars().all()
            for it in items:
                qty = int(it.confirmed_qty or it.requested_qty or 0)
                if qty <= 0:
                    continue
                sp = (
                    await db.execute(
                        select(StoreProduct)
                        .where(StoreProduct.store_id == pk.store_id, StoreProduct.product_id == it.product_id)
                        .with_for_update()
                    )
                ).scalar_one_or_none()
                if sp:
                    release_amt = min(qty, int(sp.reserved_stock))
                    sp.reserved_stock = max(0, int(sp.reserved_stock) - release_amt)
                    released_units += release_amt
            pk.stock_released = True
            pk.stock_reserved = False

        pk.status = "expired"
        history = json.loads(pk.status_history_json or "[]")
        history.append({"status": "expired", "at": ref_now.isoformat(), "reason": "automatic_hold_expiry"})
        pk.status_history_json = json.dumps(history)

        db.add(
            Notification(
                user_id=pk.user_id,
                target_role="customer",
                category="pickup_expired",
                title="Pickup reservation expired",
                message=f"Pickup request {str(pk.id)[:8]} expired after the hold window; reserved stock was released.",
                is_demo=False,
            )
        )
        db.add(
            Notification(
                user_id=None,
                target_role="retailer",
                category="pickup_expired",
                title="Pickup auto-expired",
                message=f"Pickup {str(pk.id)[:8]} expired automatically and released reserved inventory.",
                is_demo=False,
            )
        )
        db.add(
            AuditLog(
                actor_username="system_scheduler",
                actor_role="system",
                action="pickup.auto_expired",
                target_type="pickup_request",
                target_id=str(pk.id),
                details_json=json.dumps({"store_id": str(pk.store_id), "released_units": released_units}),
            )
        )
        expired_count += 1

    if expired_count > 0:
        await db.commit()

    return {"expired_count": expired_count, "released_units": released_units}


async def _notification_exists_today(db: AsyncSession, target_role: str, category: str, title: str) -> bool:
    today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    existing = (
        await db.execute(
            select(Notification.id)
            .where(
                Notification.target_role == target_role,
                Notification.category == category,
                Notification.title == title,
                Notification.created_at >= today_start,
            )
            .limit(1)
        )
    ).scalar_one_or_none()
    return existing is not None


async def generate_scheduled_notifications(db: AsyncSession) -> dict[str, int]:
    """
    Generate deduplicated daily retailer intelligence notifications for:
    near-expiry batches, stockout warnings, rising customer interest, customer response required,
    restock schedule reminders, slow-moving inventory, and stale inventory.
    """
    created = 0
    today = date.today()

    # 1. Near-expiry batches (B2B-E-09 / B2B-P-08)
    near_expiry_count = (
        await db.execute(
            select(func.count(InventoryBatch.id)).where(
                InventoryBatch.expiry_date.isnot(None),
                InventoryBatch.expiry_date <= today + timedelta(days=14),
                InventoryBatch.quantity > 0,
            )
        )
    ).scalar_one()
    if near_expiry_count > 0:
        title = "Near-expiry inventory alert"
        if not await _notification_exists_today(db, "retailer", "near_expiry", title):
            db.add(
                Notification(
                    target_role="retailer",
                    category="near_expiry",
                    title=title,
                    message=f"{near_expiry_count} active inventory batch(es) expire within 14 days. Prioritize FEFO clearance.",
                    is_demo=False,
                )
            )
            created += 1

    # 2. Predicted stockout / low-stock warnings (B2B-P-02)
    low_stock_count = (
        await db.execute(
            select(func.count(StoreProduct.id)).where(
                StoreProduct.current_stock <= StoreProduct.reorder_point
            )
        )
    ).scalar_one()
    if low_stock_count > 0:
        title = "Predicted stockout warning"
        if not await _notification_exists_today(db, "retailer", "stockout_warning", title):
            db.add(
                Notification(
                    target_role="retailer",
                    category="stockout_warning",
                    title=title,
                    message=f"{low_stock_count} store-product listing(s) are at or below reorder threshold.",
                    is_demo=False,
                )
            )
            created += 1

    # 3. Rising customer interest (B2B-P-03)
    intent_count = (
        await db.execute(
            select(func.count(CustomerEvent.id)).where(
                CustomerEvent.event_type.in_(["oos_search", "notify_me"])
            )
        )
    ).scalar_one()
    if intent_count > 0:
        title = "Rising customer demand interest"
        if not await _notification_exists_today(db, "retailer", "customer_interest", title):
            db.add(
                Notification(
                    target_role="retailer",
                    category="customer_interest",
                    title=title,
                    message=f"{intent_count} high-intent OOS search / notify-me signals recorded across local storefronts.",
                    is_demo=False,
                )
            )
            created += 1

    # 4. Customer response required on substitutions (B2B-P-06)
    sub_pending = (
        await db.execute(
            select(func.count(PickupRequestItem.id)).where(
                PickupRequestItem.item_status == "substitution_proposed"
            )
        )
    ).scalar_one()
    if sub_pending > 0:
        title = "Customer response required on pickup substitution"
        if not await _notification_exists_today(db, "retailer", "customer_response", title):
            db.add(
                Notification(
                    target_role="retailer",
                    category="customer_response",
                    title=title,
                    message=f"{sub_pending} pickup item(s) are awaiting customer confirmation on proposed substitutions.",
                    is_demo=False,
                )
            )
            created += 1

    # 5. Restock schedule reminders (B2B-J-05)
    cat_count = (
        await db.execute(
            select(func.count(CustomRestockCategory.id)).where(CustomRestockCategory.reminder_enabled.is_(True))
        )
    ).scalar_one()
    if cat_count > 0:
        title = "Scheduled restock category reminder"
        if not await _notification_exists_today(db, "retailer", "restock_reminder", title):
            db.add(
                Notification(
                    target_role="retailer",
                    category="restock_reminder",
                    title=title,
                    message=f"{cat_count} custom restock category schedule(s) have active replenishment reminders.",
                    is_demo=False,
                )
            )
            created += 1

    # 6. Slow-moving inventory alert (B2B-P-09)
    slow_count = (
        await db.execute(
            select(func.count(StoreProduct.id))
            .join(Product, StoreProduct.product_id == Product.id)
            .where(Product.demand_pattern == "slow", StoreProduct.current_stock > 0)
        )
    ).scalar_one()
    if slow_count > 0:
        title = "Slow-moving inventory review"
        if not await _notification_exists_today(db, "retailer", "slow_moving", title):
            db.add(
                Notification(
                    target_role="retailer",
                    category="slow_moving",
                    title=title,
                    message=f"{slow_count} slow-moving SKU listing(s) carry positive stock; review markdown eligibility.",
                    is_demo=False,
                )
            )
            created += 1

    # 7. Stale inventory reminder (B2B-P-12)
    stale_cutoff = datetime.now(timezone.utc) - timedelta(days=14)
    stale_inv = (
        await db.execute(
            select(func.count(StoreProduct.id)).where(StoreProduct.updated_at < stale_cutoff)
        )
    ).scalar_one()
    if stale_inv > 0:
        title = "Stale inventory audit reminder"
        if not await _notification_exists_today(db, "retailer", "stale_inventory", title):
            db.add(
                Notification(
                    target_role="retailer",
                    category="stale_inventory",
                    title=title,
                    message=f"{stale_inv} store-product listing(s) have not been updated in over 14 days.",
                    is_demo=False,
                )
            )
            created += 1

    if created > 0:
        await db.commit()
    return {"notifications_created": created}
