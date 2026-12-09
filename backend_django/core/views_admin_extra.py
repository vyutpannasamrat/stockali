"""Remaining Admin Portal DRF views (Catalog Validate, Categories Merge, Duplicates, Retention, Settings, Stale Inventory, Support Requests)."""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone

from django.db import transaction
from django.db.models import Count, Q
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from core.auth import require_roles
from core.models import (
    AuditLog,
    PlatformSetting,
    Product,
    StoreProduct,
    SupportRequest,
    User,
)


@api_view(["GET"])
@permission_classes([IsAuthenticated, require_roles("admin")])
def admin_retailers_pending_view(request):
    rows = User.objects.filter(retailer_status="pending").order_by("-created_at")[:100]
    return Response(
        [
            {
                "id": str(u.id),
                "username": u.username,
                "retailer_status": u.retailer_status,
                "business_name": u.business_name,
                "city": u.city,
                "created_at": u.created_at.isoformat() if u.created_at else None,
            }
            for u in rows
        ]
    )


@api_view(["GET"])
@permission_classes([IsAuthenticated, require_roles("admin")])
def admin_catalog_validate_view(request):
    missing_barcode = Product.objects.filter(Q(barcode__isnull=True) | Q(barcode="")).count()
    zero_price = Product.objects.filter(unit_price__lte=0).count()
    return Response({"total_products": Product.objects.count(), "missing_barcode": missing_barcode, "invalid_price": zero_price})


@api_view(["POST"])
@permission_classes([IsAuthenticated, require_roles("admin")])
def admin_categories_merge_view(request):
    src = (request.data.get("source_category") or "").strip()
    dst = (request.data.get("target_category") or "").strip()
    if not src or not dst:
        return Response({"detail": "source_category and target_category required"}, status=status.HTTP_422_UNPROCESSABLE_ENTITY)
    updated = Product.objects.filter(category=src).update(category=dst)
    AuditLog.objects.create(actor_username=request.user.username, actor_role=request.user.role, action="admin.categories.merge", target_type="category", target_id=dst, details_json=json.dumps({"source": src, "updated": updated}))
    return Response({"updated": updated, "target_category": dst})


@api_view(["GET"])
@permission_classes([IsAuthenticated, require_roles("admin")])
def admin_duplicates_view(request):
    dups = list(Product.objects.values("name").annotate(cnt=Count("id")).filter(cnt__gt=1)[:50])
    return Response({"duplicate_names": [{"name": d["name"], "count": d["cnt"]} for d in dups]})


@api_view(["POST"])
@permission_classes([IsAuthenticated, require_roles("admin")])
def admin_duplicates_merge_view(request):
    raw_keep = request.data.get("keep_product_id")
    raw_drop = request.data.get("drop_product_id")
    if not raw_keep or not raw_drop:
        return Response({"detail": "keep_product_id and drop_product_id are required"}, status=status.HTTP_400_BAD_REQUEST)
    try:
        keep_id = uuid.UUID(str(raw_keep))
        drop_id = uuid.UUID(str(raw_drop))
    except ValueError:
        return Response({"detail": "Invalid product UUID"}, status=status.HTTP_400_BAD_REQUEST)
    with transaction.atomic():
        StoreProduct.objects.filter(product_id=drop_id).update(product_id=keep_id)
        Product.objects.filter(id=drop_id).delete()
        AuditLog.objects.create(actor_username=request.user.username, actor_role=request.user.role, action="admin.duplicates.merge", target_type="product", target_id=str(keep_id), details_json=json.dumps({"dropped": str(drop_id)}))
    return Response({"kept_id": str(keep_id), "merged_id": str(drop_id)})


@api_view(["POST"])
@permission_classes([IsAuthenticated, require_roles("admin")])
def admin_retention_purge_view(request):
    days = int(request.data.get("days", 365))
    return Response({"status": "dry_run_ok", "retention_days": days})


@api_view(["GET"])
@permission_classes([IsAuthenticated, require_roles("admin")])
def admin_settings_list_view(request):
    rows = PlatformSetting.objects.all()
    return Response([{"key": r.key, "value": json.loads(r.value_json or "{}")} for r in rows])


@api_view(["PUT"])
@permission_classes([IsAuthenticated, require_roles("admin")])
def admin_settings_update_view(request, key):
    val = json.dumps(request.data.get("value", request.data))
    obj, _ = PlatformSetting.objects.update_or_create(key=key, defaults={"value_json": val})
    return Response({"key": obj.key, "value": json.loads(obj.value_json)})


@api_view(["GET"])
@permission_classes([IsAuthenticated, require_roles("admin")])
def admin_stale_inventory_view(request):
    cutoff = datetime.now(timezone.utc) - timedelta(days=14)
    rows = StoreProduct.objects.select_related("store", "product").filter(updated_at__lt=cutoff).order_by("updated_at")[:100]
    return Response([{"store_id": str(sp.store_id), "store_name": sp.store.name, "product_id": str(sp.product_id), "product_name": sp.product.name, "updated_at": sp.updated_at.isoformat()} for sp in rows])


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def admin_support_requests_view(request):
    if request.method == "GET":
        if request.user.role != "admin":
            return Response({"detail": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)
        rows = SupportRequest.objects.order_by("-created_at")[:100]
        return Response([{"id": str(s.id), "reporter_username": s.reporter_username, "target_type": s.target_type, "target_id": s.target_id, "subject": s.subject, "status": s.status} for s in rows])
    sr = SupportRequest.objects.create(
        reporter_username=request.user.username,
        target_type=request.data.get("target_type", "general"),
        target_id=request.data.get("target_id"),
        subject=request.data["subject"],
        description=request.data["description"],
        status="open",
    )
    return Response({"id": str(sr.id), "status": sr.status}, status=status.HTTP_201_CREATED)


@api_view(["POST"])
@permission_classes([IsAuthenticated, require_roles("admin")])
def admin_support_resolve_view(request, req_id):
    sr = SupportRequest.objects.filter(id=req_id).first()
    if not sr:
        return Response({"detail": "Not found"}, status=status.HTTP_404_NOT_FOUND)
    sr.status = request.data.get("status", "resolved")
    sr.resolution_notes = request.data.get("resolution_notes", "")
    sr.save()
    return Response({"id": str(sr.id), "status": sr.status})
