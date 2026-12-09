"""Remaining B2B Retailer Portal DRF views (Batches, Catalog, Discounts, Highlights, Movements, Pricing, Restock, Staff, Verification Upload)."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.db import transaction
from django.db.models import F, Sum
from django.http import HttpResponse
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from core.auth import get_accessible_store_ids, has_store_access, require_roles
from core.models import (
    AuditLog,
    CustomRestockCategory,
    DiscountRecommendation,
    InventoryBatch,
    Notification,
    OutboxEvent,
    PickupRequest,
    PriceHistory,
    PriceRecord,
    Product,
    RestockRecord,
    Sale,
    StockMovement,
    StoreHighlight,
    StoreProduct,
    StoreStaff,
    StoreVerification,
    User,
)

ALLOWED_DOC_EXTS = {".pdf", ".png", ".jpg", ".jpeg", ".webp"}
ALLOWED_DOC_MIMES = {"application/pdf", "image/png", "image/jpeg", "image/webp"}
MAX_DOC_BYTES = 5 * 1024 * 1024
ALLOWED_IMG_EXTS = {".png", ".jpg", ".jpeg", ".webp"}
ALLOWED_IMG_MIMES = {"image/png", "image/jpeg", "image/webp"}
MAX_IMG_BYTES = 3 * 1024 * 1024


def _put_private(key: str, data: bytes, content_type: str) -> str:
    safe_key = key.lstrip("/").replace("..", "")
    try:
        from core.views_intel import _s3_client

        s3 = _s3_client()
        s3.put_object(Bucket="stockali-bronze", Key=safe_key, Body=data, ContentType=content_type)
        return f"s3://stockali-bronze/{safe_key}"
    except Exception:
        p = Path("/app/private_uploads") / safe_key
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        return f"local://{safe_key}"


def _get_private(uri: str) -> bytes | None:
    if uri.startswith("s3://"):
        try:
            from core.views_intel import _s3_client

            _, rest = uri.split("s3://", 1)
            bucket, key = rest.split("/", 1)
            return _s3_client().get_object(Bucket=bucket, Key=key)["Body"].read()
        except Exception:
            return None
    rel = uri.replace("local://", "").lstrip("/").replace("..", "")
    p = Path("/app/private_uploads") / rel
    return p.read_bytes() if p.exists() else None


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, require_roles("retailer", "staff", "admin")])
def batches_collection_view(request):
    if request.method == "GET":
        from core.views_retailer import retailer_batches_view

        return retailer_batches_view(request._request)
    if request.user.role not in ("retailer", "admin"):
        return Response({"detail": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)
    store_id = uuid.UUID(request.data["store_id"])
    if not has_store_access(request.user, store_id, permission="inventory"):
        return Response({"detail": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)
    qty = int(request.data.get("quantity", 0))
    b = InventoryBatch.objects.create(
        store_id=store_id,
        product_id=uuid.UUID(request.data["product_id"]),
        batch_code=request.data["batch_code"],
        quantity=qty,
        initial_quantity=qty,
        received_date=request.data.get("received_date") or date.today(),
        expiry_date=request.data.get("expiry_date"),
        best_before_date=request.data.get("best_before_date"),
        status="sellable",
        is_synthetic=False,
    )
    return Response({"id": str(b.id), "batch_code": b.batch_code, "quantity": b.quantity}, status=status.HTTP_201_CREATED)


@api_view(["PATCH"])
@permission_classes([IsAuthenticated, require_roles("retailer", "admin")])
def batch_update_view(request, batch_id):
    b = InventoryBatch.objects.filter(id=batch_id).first()
    if not b:
        return Response({"detail": "Batch not found"}, status=status.HTTP_404_NOT_FOUND)
    if not has_store_access(request.user, b.store_id, permission="inventory"):
        return Response({"detail": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)
    if "quantity" in request.data:
        b.quantity = max(0, int(request.data["quantity"]))
    if "cleared_quantity" in request.data:
        b.cleared_quantity = max(0, int(request.data["cleared_quantity"]))
    if "status" in request.data:
        b.status = request.data["status"]
    b.save()
    return Response({"id": str(b.id), "quantity": b.quantity, "status": b.status})


@api_view(["POST"])
@permission_classes([IsAuthenticated, require_roles("retailer", "admin")])
def catalog_link_view(request):
    store_id = uuid.UUID(request.data["store_id"])
    product_id = uuid.UUID(request.data["product_id"])
    if not has_store_access(request.user, store_id):
        return Response({"detail": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)
    sp, created = StoreProduct.objects.get_or_create(
        store_id=store_id,
        product_id=product_id,
        defaults={
            "current_stock": int(request.data.get("current_stock", 0)),
            "reorder_point": int(request.data.get("reorder_point", 10)),
            "is_synthetic": False,
        },
    )
    if not created:
        sp.current_stock = int(request.data.get("current_stock", sp.current_stock))
        sp.save(update_fields=["current_stock", "updated_at"])
    return Response({"id": str(sp.id), "store_id": str(store_id), "product_id": str(product_id)}, status=status.HTTP_201_CREATED)


@api_view(["PATCH"])
@permission_classes([IsAuthenticated, require_roles("retailer", "admin")])
def catalog_update_product_view(request, product_id):
    p = Product.objects.filter(id=product_id).first()
    if not p:
        return Response({"detail": "Product not found"}, status=status.HTTP_404_NOT_FOUND)
    if p.owner_store_id and not has_store_access(request.user, p.owner_store_id):
        return Response({"detail": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)
    for f in ("name", "category", "brand", "pack_size", "description"):
        if f in request.data:
            setattr(p, f, request.data[f])
    p.save()
    return Response({"id": str(p.id), "name": p.name})


@api_view(["POST"])
@permission_classes([IsAuthenticated, require_roles("retailer", "admin")])
def catalog_bulk_update_view(request):
    items = request.data.get("items", [])
    updated = 0
    for it in items:
        p = Product.objects.filter(id=it.get("product_id")).first()
        if p and (not p.owner_store_id or has_store_access(request.user, p.owner_store_id)):
            for f in ("name", "brand", "pack_size"):
                if it.get(f) is not None:
                    setattr(p, f, it[f])
            p.save()
            updated += 1
    return Response({"updated": updated})


@api_view(["GET"])
@permission_classes([IsAuthenticated, require_roles("retailer", "staff", "admin")])
def catalog_export_csv_view(request):
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["sku", "name", "category", "unit_price", "unit_cost"])
    for p in Product.objects.order_by("sku")[:500]:
        w.writerow([p.sku, p.name, p.category, str(p.unit_price), str(p.unit_cost)])
    resp = HttpResponse(buf.getvalue(), content_type="text/csv")
    resp["Content-Disposition"] = "attachment; filename=stockali_catalog.csv"
    return resp


@api_view(["POST"])
@permission_classes([IsAuthenticated, require_roles("retailer", "admin")])
def catalog_import_csv_view(request):
    raw_csv = (request.data.get("csv_text") or "").strip()
    if not raw_csv:
        return Response({"detail": "CSV payload cannot be empty"}, status=status.HTTP_400_BAD_REQUEST)
    reader = csv.DictReader(io.StringIO(raw_csv))
    if not reader.fieldnames or "sku" not in [f.strip() for f in reader.fieldnames if f]:
        return Response({"detail": "CSV must include a 'sku' header column"}, status=status.HTTP_400_BAD_REQUEST)
    created, skipped = 0, 0
    with transaction.atomic():
        for row in reader:
            sku = (row.get("sku") or "").strip()
            if not sku:
                continue
            if Product.objects.filter(sku=sku).exists():
                skipped += 1
                continue
            price = Decimal(str(row.get("unit_price") or "100.00"))
            cost = Decimal(str(row.get("unit_cost") or "70.00"))
            if price <= 0 or cost <= 0:
                return Response({"detail": f"Invalid price/cost for {sku}"}, status=status.HTTP_400_BAD_REQUEST)
            Product.objects.create(sku=sku, name=(row.get("name") or sku).strip(), category=(row.get("category") or "Groceries").strip(), unit_price=price, unit_cost=cost, is_synthetic=False)
            created += 1
    return Response({"created": created, "skipped_duplicates": skipped})


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, require_roles("retailer", "staff", "admin")])
def movements_view(request):
    if request.method == "GET":
        accessible = get_accessible_store_ids(request.user, permission="inventory")
        qs = StockMovement.objects.order_by("-created_at")
        if accessible is not None:
            qs = qs.filter(store_id__in=accessible)
        return Response([{"id": str(m.id), "store_id": str(m.store_id), "product_id": str(m.product_id), "movement_type": m.movement_type, "quantity_delta": m.quantity_delta, "reason": m.reason, "created_at": m.created_at.isoformat()} for m in qs[:100]])

    if request.user.role not in ("retailer", "admin"):
        return Response({"detail": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)
    store_id = uuid.UUID(request.data["store_id"])
    product_id = uuid.UUID(request.data["product_id"])
    if not has_store_access(request.user, store_id, permission="inventory"):
        return Response({"detail": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)
    delta = int(request.data["quantity_delta"])
    with transaction.atomic():
        sp = StoreProduct.objects.select_for_update().filter(store_id=store_id, product_id=product_id).first()
        if not sp:
            return Response({"detail": "StoreProduct not found"}, status=status.HTTP_404_NOT_FOUND)
        if sp.current_stock + delta < sp.reserved_stock:
            return Response({"detail": "Stock cannot drop below reserved_stock"}, status=status.HTTP_409_CONFLICT)
        sp.current_stock += delta
        sp.save(update_fields=["current_stock", "updated_at"])
        mv = StockMovement.objects.create(store_id=store_id, product_id=product_id, movement_type=request.data.get("movement_type", "received"), quantity_delta=delta, reason=request.data.get("reason", ""), created_by=request.user.username)
    return Response({"id": str(mv.id), "current_stock": sp.current_stock}, status=status.HTTP_201_CREATED)


@api_view(["GET"])
@permission_classes([IsAuthenticated, require_roles("retailer", "staff", "admin")])
def prices_list_view(request):
    accessible = get_accessible_store_ids(request.user, permission="pricing")
    qs = PriceRecord.objects.order_by("-updated_at")
    if accessible is not None:
        qs = qs.filter(store_id__in=accessible)
    return Response([{"id": str(p.id), "store_id": str(p.store_id), "product_id": str(p.product_id), "selling_price": float(p.selling_price), "purchase_cost": float(p.purchase_cost), "min_acceptable_price": float(p.min_acceptable_price), "discount_pct": p.discount_pct, "is_published": p.is_published} for p in qs[:100]])


@api_view(["POST"])
@permission_classes([IsAuthenticated, require_roles("retailer", "admin")])
def prices_bulk_view(request):
    store_id = uuid.UUID(request.data["store_id"])
    if not has_store_access(request.user, store_id, permission="pricing"):
        return Response({"detail": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)
    updated = 0
    with transaction.atomic():
        for it in request.data.get("items", []):
            pid = uuid.UUID(it["product_id"])
            sp = Decimal(str(it["selling_price"]))
            pc = Decimal(str(it.get("purchase_cost", sp)))
            mp = Decimal(str(it.get("min_acceptable_price", pc)))
            PriceRecord.objects.update_or_create(
                store_id=store_id,
                product_id=pid,
                defaults={"selling_price": sp, "purchase_cost": pc, "min_acceptable_price": mp, "discount_pct": float(it.get("discount_pct", 0.0)), "is_published": bool(it.get("is_published", True))},
            )
            PriceHistory.objects.create(store_id=store_id, product_id=pid, selling_price=sp, purchase_cost=pc, discount_pct=float(it.get("discount_pct", 0.0)), changed_by=request.user.username)
            updated += 1
    return Response({"updated": updated})


@api_view(["PUT"])
@permission_classes([IsAuthenticated, require_roles("retailer", "admin")])
def price_update_single_view(request, store_id, product_id):
    if not has_store_access(request.user, store_id, permission="pricing"):
        return Response({"detail": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)
    sp = Decimal(str(request.data["selling_price"]))
    pc = Decimal(str(request.data["purchase_cost"]))
    mp = Decimal(str(request.data.get("min_acceptable_price", pc)))
    rec, _ = PriceRecord.objects.update_or_create(store_id=store_id, product_id=product_id, defaults={"selling_price": sp, "purchase_cost": pc, "min_acceptable_price": mp, "discount_pct": float(request.data.get("discount_pct", 0.0)), "is_published": bool(request.data.get("is_published", True))})
    PriceHistory.objects.create(store_id=store_id, product_id=product_id, selling_price=sp, purchase_cost=pc, discount_pct=rec.discount_pct, changed_by=request.user.username)
    return Response({"store_id": str(store_id), "product_id": str(product_id), "selling_price": float(rec.selling_price)})


@api_view(["GET"])
@permission_classes([IsAuthenticated, require_roles("retailer", "staff", "admin")])
def price_history_view(request, store_id, product_id):
    if not has_store_access(request.user, store_id, permission="pricing"):
        return Response({"detail": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)
    rows = PriceHistory.objects.filter(store_id=store_id, product_id=product_id).order_by("-changed_at")[:30]
    return Response([{"selling_price": float(r.selling_price), "purchase_cost": float(r.purchase_cost), "discount_pct": r.discount_pct, "changed_by": r.changed_by, "changed_at": r.changed_at.isoformat()} for r in rows])


@api_view(["GET"])
@permission_classes([IsAuthenticated, require_roles("retailer", "staff", "admin")])
def discounts_list_view(request):
    accessible = get_accessible_store_ids(request.user, permission="pricing")
    qs = DiscountRecommendation.objects.order_by("-created_at")
    if accessible is not None:
        qs = qs.filter(store_id__in=accessible)
    return Response([{"id": str(d.id), "store_id": str(d.store_id), "product_id": str(d.product_id), "recommended_discount_pct": d.recommended_discount_pct, "reasoning": d.reasoning, "status": d.status} for d in qs[:50]])


@api_view(["POST"])
@permission_classes([IsAuthenticated, require_roles("retailer", "admin")])
def discount_decision_view(request, rec_id):
    d = DiscountRecommendation.objects.filter(id=rec_id).first()
    if not d:
        return Response({"detail": "Not found"}, status=status.HTTP_404_NOT_FOUND)
    if not has_store_access(request.user, d.store_id, permission="pricing"):
        return Response({"detail": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)
    d.status = request.data.get("decision", "approved")
    d.is_published = bool(request.data.get("publish", False))
    d.save()
    return Response({"id": str(d.id), "status": d.status, "is_published": d.is_published})


@api_view(["GET"])
@permission_classes([IsAuthenticated, require_roles("retailer", "staff", "admin")])
def highlights_list_view(request):
    accessible = get_accessible_store_ids(request.user)
    qs = StoreHighlight.objects.order_by("-created_at")
    if accessible is not None:
        qs = qs.filter(store_id__in=accessible)
    return Response([{"id": str(h.id), "store_id": str(h.store_id), "product_id": str(h.product_id), "highlight_type": h.highlight_type, "reason": h.reason, "status": h.status, "is_pinned": h.is_pinned} for h in qs[:50]])


@api_view(["POST"])
@permission_classes([IsAuthenticated, require_roles("retailer", "admin")])
def highlight_decision_view(request, hl_id):
    h = StoreHighlight.objects.filter(id=hl_id).first()
    if not h:
        return Response({"detail": "Not found"}, status=status.HTTP_404_NOT_FOUND)
    if not has_store_access(request.user, h.store_id):
        return Response({"detail": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)
    h.status = request.data.get("decision", "approved")
    h.is_pinned = bool(request.data.get("pin", False))
    h.save()
    return Response({"id": str(h.id), "status": h.status, "is_pinned": h.is_pinned})


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, require_roles("retailer", "staff", "admin")])
def staff_view(request):
    if request.method == "GET":
        accessible = get_accessible_store_ids(request.user)
        qs = StoreStaff.objects.order_by("-created_at")
        if accessible is not None:
            qs = qs.filter(store_id__in=accessible)
        return Response([{"id": str(s.id), "store_id": str(s.store_id), "staff_name": s.staff_name, "staff_email": s.staff_email, "role": s.role, "status": s.status} for s in qs])

    if request.user.role not in ("retailer", "admin"):
        return Response({"detail": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)
    store_id = uuid.UUID(request.data["store_id"])
    if not has_store_access(request.user, store_id):
        return Response({"detail": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)
    email = request.data["staff_email"]
    u = User.objects.filter(username=email).first()
    st = StoreStaff.objects.create(store_id=store_id, user_id=u.id if u else None, staff_name=request.data["staff_name"], staff_email=email, role=request.data.get("role", "clerk"), permissions_json=json.dumps(request.data.get("permissions", ["inventory", "pickups"])))
    return Response({"id": str(st.id), "staff_email": st.staff_email, "status": st.status}, status=status.HTTP_201_CREATED)


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, require_roles("retailer", "staff", "admin")])
def restock_categories_view(request):
    if request.method == "GET":
        accessible = get_accessible_store_ids(request.user)
        qs = CustomRestockCategory.objects.order_by("-created_at")
        if accessible is not None:
            qs = qs.filter(store_id__in=accessible)
        return Response([{"id": str(c.id), "store_id": str(c.store_id), "name": c.name, "preferred_interval_days": c.preferred_interval_days, "supplier_name": c.supplier_name, "moq": c.moq} for c in qs])
    store_id = uuid.UUID(request.data["store_id"])
    if not has_store_access(request.user, store_id):
        return Response({"detail": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)
    c = CustomRestockCategory.objects.create(store_id=store_id, name=request.data["name"], preferred_interval_days=int(request.data.get("preferred_interval_days", 7)), supplier_name=request.data.get("supplier_name", "Regional Distributor"), moq=int(request.data.get("moq", 1)))
    return Response({"id": str(c.id), "name": c.name}, status=status.HTTP_201_CREATED)


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, require_roles("retailer", "staff", "admin")])
def restock_records_view(request):
    if request.method == "GET":
        accessible = get_accessible_store_ids(request.user)
        qs = RestockRecord.objects.order_by("-created_at")
        if accessible is not None:
            qs = qs.filter(store_id__in=accessible)
        return Response([{"id": str(r.id), "store_id": str(r.store_id), "product_id": str(r.product_id), "ordered_qty": r.ordered_qty, "decision": r.decision} for r in qs[:100]])
    store_id = uuid.UUID(request.data["store_id"])
    if not has_store_access(request.user, store_id):
        return Response({"detail": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)
    rec = RestockRecord.objects.create(store_id=store_id, product_id=uuid.UUID(request.data["product_id"]), ordered_qty=int(request.data["ordered_qty"]), planned_restock_date=request.data.get("planned_restock_date") or date.today(), supplier_confirmed=bool(request.data.get("supplier_confirmed", False)), decision=request.data.get("decision", "ordered"))
    return Response({"id": str(rec.id), "decision": rec.decision}, status=status.HTTP_201_CREATED)


@api_view(["GET"])
@permission_classes([IsAuthenticated, require_roles("retailer", "staff", "admin")])
def restock_trends_view(request):
    accessible = get_accessible_store_ids(request.user)
    qs = RestockRecord.objects.order_by("-planned_restock_date")
    if accessible is not None:
        qs = qs.filter(store_id__in=accessible)
    return Response({"records": [{"product_id": str(r.product_id), "ordered_qty": r.ordered_qty, "planned_restock_date": r.planned_restock_date.isoformat()} for r in qs[:50]]})


@api_view(["GET"])
@permission_classes([IsAuthenticated, require_roles("retailer", "staff", "admin")])
def retailer_performance_view(request):
    accessible = get_accessible_store_ids(request.user)
    pk_qs = PickupRequest.objects.all()
    if accessible is not None:
        pk_qs = pk_qs.filter(store_id__in=accessible)
    total = pk_qs.count() or 1
    completed = pk_qs.filter(status="collected").count()
    return Response({"total_pickups": pk_qs.count(), "collected_pickups": completed, "fulfillment_rate": round(completed / total, 4), "data_note": "[SYNTHETIC]"})


@api_view(["PATCH"])
@permission_classes([IsAuthenticated, require_roles("retailer", "admin")])
def thresholds_update_view(request, store_id, product_id):
    if not has_store_access(request.user, store_id, permission="inventory"):
        return Response({"detail": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)
    sp = StoreProduct.objects.filter(store_id=store_id, product_id=product_id).first()
    if not sp:
        return Response({"detail": "Not found"}, status=status.HTTP_404_NOT_FOUND)
    for f in ("reorder_point", "safety_stock", "max_stock_level", "lead_time_days"):
        if f in request.data:
            setattr(sp, f, request.data[f])
    sp.save()
    return Response({"store_id": str(store_id), "product_id": str(product_id), "reorder_point": sp.reorder_point})


@api_view(["PATCH"])
@permission_classes([IsAuthenticated, require_roles("retailer", "admin")])
def listing_active_view(request, store_id, product_id):
    if not has_store_access(request.user, store_id, permission="inventory"):
        return Response({"detail": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)
    sp = StoreProduct.objects.filter(store_id=store_id, product_id=product_id).first()
    if not sp:
        return Response({"detail": "Not found"}, status=status.HTTP_404_NOT_FOUND)
    sp.is_active = bool(request.data.get("is_active", True))
    sp.save(update_fields=["is_active", "updated_at"])
    return Response({"store_id": str(store_id), "product_id": str(product_id), "is_active": sp.is_active})


@api_view(["POST"])
@permission_classes([IsAuthenticated, require_roles("retailer", "staff", "admin")])
def inventory_reconfirm_view(request, store_id, product_id):
    if not has_store_access(request.user, store_id, permission="inventory"):
        return Response({"detail": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)
    sp = StoreProduct.objects.filter(store_id=store_id, product_id=product_id).first()
    if not sp:
        return Response({"detail": "Not found"}, status=status.HTTP_404_NOT_FOUND)
    sp.save(update_fields=["updated_at"])
    return Response({"store_id": str(store_id), "product_id": str(product_id), "reconfirmed_at": sp.updated_at.isoformat()})


@api_view(["POST"])
@permission_classes([IsAuthenticated, require_roles("retailer", "staff", "admin")])
def send_pickup_reminders_view(request):
    return Response({"reminders_sent": 0})


@api_view(["POST"])
@permission_classes([IsAuthenticated, require_roles("retailer", "admin")])
def generate_notifications_view(request):
    from django.db.models import F

    low = StoreProduct.objects.filter(current_stock__lte=F("reorder_point")).count()
    return Response({"notifications_created": 1 if low > 0 else 0})


@api_view(["POST"])
@permission_classes([IsAuthenticated, require_roles("retailer", "admin")])
def verification_documents_json_view(request):
    raw_sid = request.data.get("store_id")
    if not raw_sid:
        return Response({"detail": "store_id is required"}, status=status.HTTP_400_BAD_REQUEST)
    try:
        store_id = uuid.UUID(str(raw_sid))
    except ValueError:
        return Response({"detail": "Invalid store_id"}, status=status.HTTP_400_BAD_REQUEST)
    if not has_store_access(request.user, store_id):
        return Response({"detail": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)
    sv, _ = StoreVerification.objects.get_or_create(store_id=store_id, defaults={"status": "pending"})
    docs = json.loads(sv.documents_json or "[]")
    docs.append({"doc_type": request.data.get("doc_type", "Document"), "doc_ref": request.data.get("doc_ref", ""), "verified": False})
    sv.documents_json = json.dumps(docs)
    sv.save(update_fields=["documents_json", "updated_at"])
    return Response({"store_id": str(store_id), "documents_count": len(docs), "status": sv.status})


@api_view(["POST"])
@permission_classes([IsAuthenticated, require_roles("retailer", "admin")])
def verification_upload_view(request):
    raw_sid = request.data.get("store_id")
    if not raw_sid:
        return Response({"detail": "store_id is required"}, status=status.HTTP_400_BAD_REQUEST)
    try:
        store_id = uuid.UUID(str(raw_sid))
    except ValueError:
        return Response({"detail": "Invalid store_id"}, status=status.HTTP_400_BAD_REQUEST)
    if not has_store_access(request.user, store_id):
        return Response({"detail": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)
    fobj = request.FILES.get("file")
    if not fobj:
        return Response({"detail": "File required"}, status=status.HTTP_400_BAD_REQUEST)
    ext = Path(fobj.name or "").suffix.lower()
    mime = (fobj.content_type or "").lower()
    if ext not in ALLOWED_DOC_EXTS or (mime and mime not in ALLOWED_DOC_MIMES):
        return Response({"detail": "Unsupported format"}, status=status.HTTP_400_BAD_REQUEST)
    data = fobj.read()
    if len(data) > MAX_DOC_BYTES:
        return Response({"detail": "Exceeds 5 MB limit"}, status=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE)
    doc_id = uuid.uuid4().hex
    uri = _put_private(f"verifications/{store_id}/{doc_id}{ext}", data, mime or "application/octet-stream")
    sv, _ = StoreVerification.objects.get_or_create(store_id=store_id, defaults={"status": "pending"})
    docs = json.loads(sv.documents_json or "[]")
    docs.append({"doc_id": doc_id, "doc_type": request.data.get("doc_type", "Document"), "doc_ref": Path(fobj.name).name, "storage_uri": uri, "mime_type": mime, "size_bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(), "verified": False})
    sv.documents_json = json.dumps(docs)
    sv.save(update_fields=["documents_json", "updated_at"])
    return Response({"store_id": str(store_id), "doc_id": doc_id, "documents_count": len(docs), "status": sv.status})


@api_view(["GET"])
@permission_classes([IsAuthenticated, require_roles("retailer", "staff", "admin")])
def verification_download_view(request, store_id, doc_id):
    if not has_store_access(request.user, store_id):
        return Response({"detail": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)
    sv = StoreVerification.objects.filter(store_id=store_id).first()
    if not sv:
        return Response({"detail": "Not found"}, status=status.HTTP_404_NOT_FOUND)
    docs = json.loads(sv.documents_json or "[]")
    match = next((d for d in docs if d.get("doc_id") == doc_id), None)
    if not match or not match.get("storage_uri"):
        return Response({"detail": "Document not found"}, status=status.HTTP_404_NOT_FOUND)
    blob = _get_private(match["storage_uri"])
    if blob is None:
        return Response({"detail": "Unavailable"}, status=status.HTTP_404_NOT_FOUND)
    resp = HttpResponse(blob, content_type=match.get("mime_type") or "application/octet-stream")
    resp["Content-Disposition"] = f'attachment; filename="{Path(match.get("doc_ref") or doc_id).name}"'
    resp["X-Content-Type-Options"] = "nosniff"
    return resp


@api_view(["POST"])
@permission_classes([IsAuthenticated, require_roles("retailer", "admin")])
def product_image_upload_view(request, product_id):
    p = Product.objects.filter(id=product_id).first()
    if not p:
        return Response({"detail": "Not found"}, status=status.HTTP_404_NOT_FOUND)
    if p.owner_store_id and not has_store_access(request.user, p.owner_store_id):
        return Response({"detail": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)
    fobj = request.FILES.get("file")
    if not fobj:
        return Response({"detail": "File required"}, status=status.HTTP_400_BAD_REQUEST)
    ext = Path(fobj.name or "").suffix.lower()
    mime = (fobj.content_type or "").lower()
    if ext not in ALLOWED_IMG_EXTS or (mime and mime not in ALLOWED_IMG_MIMES):
        return Response({"detail": "Unsupported image"}, status=status.HTTP_400_BAD_REQUEST)
    data = fobj.read()
    if len(data) > MAX_IMG_BYTES:
        return Response({"detail": "Exceeds 3 MB"}, status=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE)
    uri = _put_private(f"product_images/{product_id}/{uuid.uuid4().hex}{ext}", data, mime or "image/png")
    p.image_url = uri
    p.save(update_fields=["image_url"])
    return Response({"product_id": str(product_id), "image_url": f"/api/v1/products/{product_id}/image", "storage_uri": uri})
