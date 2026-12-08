"""Celery background tasks for STOCKALI Django backend."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from celery import shared_task
from django.db import transaction

from core.models import AuditLog, Notification, PickupRequest, PickupRequestItem, StoreProduct


@shared_task(name="core.tasks.expire_stale_pickups_task")
def expire_stale_pickups_task() -> dict:
    """Idempotently expire stale pickup requests past their hold window and release reserved stock."""
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(hours=4)
    expired = 0
    released = 0

    with transaction.atomic():
        stale = (
            PickupRequest.objects.filter(status__in=["submitted", "accepted", "packing"])
            .filter(expires_at__lte=now)
            | PickupRequest.objects.filter(status__in=["submitted", "accepted", "packing"], expires_at__isnull=True, created_at__lte=cutoff)
        )
        for pk in stale:
            if pk.stock_reserved and not pk.stock_released:
                for it in PickupRequestItem.objects.filter(pickup_request_id=pk.id):
                    qty = int(it.confirmed_qty or it.requested_qty or 0)
                    if qty <= 0:
                        continue
                    sp = (
                        StoreProduct.objects.select_for_update()
                        .filter(store_id=pk.store_id, product_id=it.product_id)
                        .first()
                    )
                    if sp:
                        amt = min(qty, int(sp.reserved_stock))
                        sp.reserved_stock = max(0, int(sp.reserved_stock) - amt)
                        sp.save(update_fields=["reserved_stock", "updated_at"])
                        released += amt
                pk.stock_released = True
                pk.stock_reserved = False
            pk.status = "expired"
            hist = json.loads(pk.status_history_json or "[]")
            hist.append({"status": "expired", "at": now.isoformat(), "reason": "celery_hold_expiry"})
            pk.status_history_json = json.dumps(hist)
            pk.save(update_fields=["status", "stock_reserved", "stock_released", "status_history_json", "updated_at"])

            Notification.objects.create(
                user_id=pk.user_id,
                target_role="customer",
                category="pickup_expired",
                title="Pickup reservation expired",
                message=f"Pickup request {str(pk.id)[:8]} expired; reserved stock released.",
                is_demo=False,
            )
            AuditLog.objects.create(
                actor_username="celery_worker",
                actor_role="system",
                action="pickup.auto_expired",
                target_type="pickup_request",
                target_id=str(pk.id),
                details_json=json.dumps({"store_id": str(pk.store_id), "released_units": released}),
            )
            expired += 1

    return {"expired_count": expired, "released_units": released}


@shared_task(name="core.tasks.generate_scheduled_notifications_task")
def generate_scheduled_notifications_task() -> dict:
    """Periodic Celery task checking low-stock store-products for retailer alerts."""
    from django.db.models import F

    low_count = StoreProduct.objects.filter(current_stock__lte=F("reorder_point")).count()
    return {"low_stock_skus": low_count}
