"""B2B Retailer Portal DRF views (Stores, Verification Upload, Pickups, Excel/CSV Import, Pricing, Batches)."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import uuid
from decimal import Decimal
from pathlib import Path

from django.contrib.gis.geos import Point
from django.db import transaction
from django.db.models import Sum
from django.http import HttpResponse
from openpyxl import load_workbook
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from core.auth import get_accessible_store_ids, has_store_access, require_roles
from core.models import (
    AuditLog,
    InventoryBatch,
    Notification,
    PickupRequest,
    PickupRequestItem,
    PriceRecord,
    Product,
    Sale,
    StockMovement,
    Store,
    StoreProduct,
    StoreStaff,
    StoreVerification,
)


@api_view(["POST"])
@permission_classes([IsAuthenticated, require_roles("retailer", "admin")])
def create_retailer_store_view(request):
    name = (request.data.get("name") or "").strip()
    address = (request.data.get("address") or "").strip()
    if len(name) < 2 or len(address) < 4:
        return Response({"detail": "Store name and address are required"}, status=status.HTTP_422_UNPROCESSABLE_ENTITY)
    lat = float(request.data.get("latitude", 12.9716))
    lon = float(request.data.get("longitude", 77.5946))
    with transaction.atomic():
        st = Store.objects.create(
            owner=request.user,
            name=name,
            region=(request.data.get("region") or "Central")[:64],
            store_type="kirana",
            address=address,
            operating_hours=request.data.get("opening_hours", "08:00 - 22:00"),
            contact_phone=request.data.get("contact_phone", "+91-80-4100-0000"),
            latitude=lat,
            longitude=lon,
            location=Point(lon, lat, srid=4326),
            is_synthetic=False,
        )
        StoreVerification.objects.create(
            store=st,
            business_category=request.data.get("business_category", "Groceries & Kirana"),
            opening_hours=st.operating_hours or "08:00 - 22:00",
            contact_phone=st.contact_phone or "+91-80-4100-0000",
            status="pending",
            verification_badge_note="Awaiting STOCKALI Admin document review.",
        )
    return Response({"id": str(st.id), "name": st.name, "owner_id": str(request.user.id), "verification_status": "pending"}, status=status.HTTP_201_CREATED)


@api_view(["GET"])
@permission_classes([IsAuthenticated, require_roles("retailer", "staff", "admin")])
def retailer_verification_view(request):
    accessible = get_accessible_store_ids(request.user)
    qs = StoreVerification.objects.select_related("store").all()
    if accessible is not None:
        qs = qs.filter(store_id__in=accessible)
    return Response(
        [
            {
                "store_id": str(sv.store_id),
                "store_name": sv.store.name,
                "business_category": sv.business_category,
                "opening_hours": sv.opening_hours,
                "contact_phone": sv.contact_phone,
                "pickup_policies": sv.pickup_policies,
                "status": sv.status,
                "verification_badge_note": sv.verification_badge_note,
                "documents": json.loads(sv.documents_json or "[]"),
            }
            for sv in qs
        ]
    )


@api_view(["GET"])
@permission_classes([IsAuthenticated, require_roles("retailer", "staff", "admin")])
def retailer_pickups_view(request):
    accessible = get_accessible_store_ids(request.user, permission="pickups")
    qs = PickupRequest.objects.order_by("-created_at")
    if accessible is not None:
        if not accessible:
            return Response([])
        qs = qs.filter(store_id__in=accessible)
    return Response(
        [
            {
                "id": str(p.id),
                "store_id": str(p.store_id),
                "status": p.status,
                "estimated_total": float(p.estimated_total),
                "stock_reserved": p.stock_reserved,
                "stock_released": p.stock_released,
                "created_at": p.created_at.isoformat() if p.created_at else None,
            }
            for p in qs[:50]
        ]
    )


@api_view(["POST"])
@permission_classes([IsAuthenticated, require_roles("retailer", "staff", "admin")])
def retailer_pickup_status_view(request, pickup_id):
    new_status = request.data.get("status")
    with transaction.atomic():
        pr = PickupRequest.objects.select_for_update().filter(id=pickup_id).first()
        if not pr:
            return Response({"detail": "Pickup request not found"}, status=status.HTTP_404_NOT_FOUND)
        if not has_store_access(request.user, pr.store_id, permission="pickups"):
            return Response({"detail": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)

        items = list(PickupRequestItem.objects.filter(pickup_request_id=pr.id))
        if new_status in ("accepted", "packing", "ready") and not pr.stock_reserved:
            for it in items:
                if it.item_status == "unavailable":
                    continue
                qty = it.confirmed_qty or it.requested_qty
                sp = StoreProduct.objects.select_for_update().filter(store_id=pr.store_id, product_id=it.product_id).first()
                if sp:
                    if sp.current_stock - sp.reserved_stock < qty:
                        return Response({"detail": "Insufficient sellable stock"}, status=status.HTTP_409_CONFLICT)
                    sp.reserved_stock += qty
                    sp.save(update_fields=["reserved_stock", "updated_at"])
            pr.stock_reserved = True
        elif new_status == "collected" and not pr.stock_released:
            for it in items:
                if it.item_status == "unavailable":
                    continue
                qty = it.confirmed_qty or it.requested_qty
                sp = StoreProduct.objects.select_for_update().filter(store_id=pr.store_id, product_id=it.product_id).first()
                if sp:
                    sp.current_stock = max(0, sp.current_stock - qty)
                    sp.reserved_stock = max(0, sp.reserved_stock - qty)
                    sp.save(update_fields=["current_stock", "reserved_stock", "updated_at"])
            pr.stock_released = True
        elif new_status in ("cancelled", "declined", "expired") and pr.stock_reserved and not pr.stock_released:
            for it in items:
                qty = it.confirmed_qty or it.requested_qty
                sp = StoreProduct.objects.select_for_update().filter(store_id=pr.store_id, product_id=it.product_id).first()
                if sp:
                    sp.reserved_stock = max(0, sp.reserved_stock - qty)
                    sp.save(update_fields=["reserved_stock", "updated_at"])
            pr.stock_released = True

        pr.status = new_status
        pr.save(update_fields=["status", "stock_reserved", "stock_released", "updated_at"])
    return Response({"id": str(pr.id), "status": pr.status, "stock_reserved": pr.stock_reserved, "stock_released": pr.stock_released})


@api_view(["POST"])
@permission_classes([IsAuthenticated, require_roles("retailer", "admin")])
def import_catalog_file_view(request):
    file_obj = request.FILES.get("file")
    preview = str(request.data.get("preview", "false")).lower() == "true"
    store_id_raw = request.data.get("store_id")
    store_uuid = uuid.UUID(store_id_raw) if store_id_raw else None
    if store_uuid and not has_store_access(request.user, store_uuid):
        return Response({"detail": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)
    if not file_obj:
        return Response({"detail": "Spreadsheet file is required"}, status=status.HTTP_400_BAD_REQUEST)

    fname = (file_obj.name or "").lower()
    raw = file_obj.read()
    parsed: list[tuple[int, dict]] = []
    if fname.endswith(".csv"):
        reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
        for idx, row in enumerate(reader, start=2):
            parsed.append((idx, {(k or "").strip().lower(): v for k, v in row.items()}))
    elif fname.endswith(".xlsx"):
        wb = load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
        rows_iter = wb.active.iter_rows(values_only=True)
        headers = [str(c).strip().lower() if c else "" for c in (next(rows_iter, None) or [])]
        for idx, vals in enumerate(rows_iter, start=2):
            if vals and any(v is not None for v in vals):
                parsed.append((idx, {headers[i]: vals[i] for i in range(min(len(headers), len(vals))) if headers[i]}))
    else:
        return Response({"detail": "Upload .csv or .xlsx"}, status=status.HTTP_400_BAD_REQUEST)

    errors, valid = [], []
    existing_skus = set(Product.objects.values_list("sku", flat=True))
    for row_num, row in parsed:
        sku = str(row.get("sku") or "").strip()
        name = str(row.get("name") or "").strip()
        if not sku or not name:
            errors.append({"row": row_num, "sku": sku, "field": "sku/name", "message": "Missing required sku or name"})
            continue
        try:
            price = Decimal(str(row.get("unit_price") or "100"))
            cost = Decimal(str(row.get("unit_cost") or "70"))
            if price <= 0 or cost < 0:
                raise ValueError
        except Exception:
            errors.append({"row": row_num, "sku": sku, "field": "unit_price", "message": "Invalid price/cost"})
            continue
        valid.append({"row": row_num, "sku": sku, "name": name, "category": str(row.get("category") or "Groceries"), "price": price, "cost": cost, "stock": int(float(row.get("current_stock") or 10)), "dup": sku in existing_skus})

    if preview:
        return Response({"preview": True, "total_rows": len(parsed), "valid_count": sum(1 for v in valid if not v["dup"]), "error_count": len(errors), "errors": errors})
    if errors:
        return Response({"detail": {"message": "Validation failed; rolled back.", "errors": errors}}, status=status.HTTP_400_BAD_REQUEST)

    created = 0
    with transaction.atomic():
        for it in valid:
            if it["dup"]:
                continue
            p = Product.objects.create(sku=it["sku"], name=it["name"], category=it["category"], unit_price=it["price"], unit_cost=it["cost"], owner_store_id=store_uuid, is_store_specific=store_uuid is not None, is_synthetic=False)
            if store_uuid:
                StoreProduct.objects.create(store_id=store_uuid, product=p, current_stock=it["stock"], reorder_point=5)
            created += 1
    return Response({"preview": False, "created": created, "errors": []})


@api_view(["GET"])
@permission_classes([IsAuthenticated, require_roles("retailer", "staff", "admin")])
def retailer_batches_view(request):
    accessible = get_accessible_store_ids(request.user, permission="inventory")
    qs = InventoryBatch.objects.order_by("expiry_date")
    if accessible is not None:
        qs = qs.filter(store_id__in=accessible)
    return Response([{"id": str(b.id), "store_id": str(b.store_id), "product_id": str(b.product_id), "batch_code": b.batch_code, "quantity": b.quantity, "status": b.status, "expiry_date": b.expiry_date.isoformat() if b.expiry_date else None} for b in qs[:100]])


@api_view(["GET"])
@permission_classes([IsAuthenticated, require_roles("retailer", "admin")])
def retailer_notifications_view(request):
    rows = Notification.objects.filter(target_role="retailer").order_by("-created_at")[:40]
    return Response([{"id": str(n.id), "category": n.category, "title": n.title, "message": n.message, "is_read": n.is_read, "created_at": n.created_at.isoformat() if n.created_at else None} for n in rows])
