"""B2C Customer Portal DRF views (Profile, Shopping Lists, Pickups, Notifications, Trends, Highlights)."""
from __future__ import annotations

import json
import uuid
from decimal import Decimal

from django.db import transaction
from django.db.models import Count
from rest_framework import status
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from core.models import (
    CustomerEvent,
    CustomerProfile,
    Notification,
    PickupRequest,
    PickupRequestItem,
    PriceRecord,
    Product,
    ShoppingList,
    ShoppingListItem,
    Store,
    StoreHighlight,
    StoreVerification,
)


def _get_or_create_profile(user) -> CustomerProfile:
    prof, _ = CustomerProfile.objects.get_or_create(user_id=user.id)
    return prof


@api_view(["GET", "PUT"])
@permission_classes([IsAuthenticated])
def customer_profile_view(request):
    prof = _get_or_create_profile(request.user)
    if request.method == "PUT":
        for field in ("preferred_language", "search_radius_km", "default_lat", "default_lon"):
            if field in request.data:
                setattr(prof, field, request.data[field])
        if "saved_locations" in request.data:
            prof.saved_locations_json = json.dumps(request.data["saved_locations"])
        if "notification_prefs" in request.data:
            prof.notification_prefs_json = json.dumps(request.data["notification_prefs"])
        if "privacy_settings" in request.data:
            prof.privacy_settings_json = json.dumps(request.data["privacy_settings"])
        if "saved_product_ids" in request.data:
            prof.saved_product_ids_json = json.dumps(request.data["saved_product_ids"])
        prof.save()
    return Response(
        {
            "user_id": str(prof.user_id),
            "preferred_language": prof.preferred_language,
            "search_radius_km": prof.search_radius_km,
            "default_lat": prof.default_lat,
            "default_lon": prof.default_lon,
            "saved_locations": json.loads(prof.saved_locations_json or "[]"),
            "notification_prefs": json.loads(prof.notification_prefs_json or "{}"),
            "privacy_settings": json.loads(prof.privacy_settings_json or "{}"),
            "saved_product_ids": json.loads(prof.saved_product_ids_json or "[]"),
            "email_verified": prof.email_verified,
        }
    )


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def verify_contact_view(request):
    prof = _get_or_create_profile(request.user)
    otp = str(request.data.get("otp") or "")
    if otp == "123456":
        prof.email_verified = True
        prof.save(update_fields=["email_verified", "updated_at"])
        return Response({"verified": True, "demo_otp": "123456"})
    return Response({"verified": False, "demo_otp": "123456", "detail": "Use demo OTP 123456"}, status=status.HTTP_400_BAD_REQUEST)


@api_view(["GET"])
@authentication_classes([])
def customer_trends_view(request):
    rows = (
        CustomerEvent.objects.filter(product_id__isnull=False)
        .values("product_id")
        .annotate(events=Count("id"))
        .order_by("-events")[:12]
    )
    prod_map = {p.id: p for p in Product.objects.filter(id__in=[r["product_id"] for r in rows])}
    return Response(
        [
            {
                "product_id": str(r["product_id"]),
                "name": prod_map[r["product_id"]].name if r["product_id"] in prod_map else "SKU",
                "category": prod_map[r["product_id"]].category if r["product_id"] in prod_map else "General",
                "events": r["events"],
                "is_synthetic": True,
            }
            for r in rows
        ]
    )


@api_view(["GET"])
@authentication_classes([])
def customer_highlights_view(request):
    rows = StoreHighlight.objects.filter(status="approved").order_by("-is_pinned", "-created_at")[:20]
    return Response(
        [
            {
                "id": str(h.id),
                "store_id": str(h.store_id),
                "product_id": str(h.product_id),
                "highlight_type": h.highlight_type,
                "reason": h.reason,
                "is_pinned": h.is_pinned,
            }
            for h in rows
        ]
    )


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def shopping_lists_view(request):
    if request.method == "GET":
        lists = ShoppingList.objects.filter(user_id=request.user.id).order_by("-created_at")[:30]
        out = []
        for sl in lists:
            items = ShoppingListItem.objects.filter(shopping_list_id=sl.id)
            out.append(
                {
                    "id": str(sl.id),
                    "store_id": str(sl.store_id),
                    "title": sl.title,
                    "status": sl.status,
                    "items": [{"id": str(it.id), "product_id": str(it.product_id), "quantity": it.quantity} for it in items],
                }
            )
        return Response(out)

    raw_sid = request.data.get("store_id")
    if not raw_sid:
        return Response({"detail": "store_id is required"}, status=status.HTTP_400_BAD_REQUEST)
    try:
        store_id = uuid.UUID(str(raw_sid))
    except ValueError:
        return Response({"detail": "Invalid store_id"}, status=status.HTTP_400_BAD_REQUEST)
    sv = StoreVerification.objects.filter(store_id=store_id).first()
    if sv and sv.status == "suspended":
        return Response({"detail": "Store is suspended"}, status=status.HTTP_403_FORBIDDEN)
    with transaction.atomic():
        sl = ShoppingList.objects.create(
            user_id=request.user.id,
            store_id=store_id,
            title=(request.data.get("title") or "My Store List")[:120],
            status="draft",
        )
        for it in request.data.get("items", []):
            ShoppingListItem.objects.create(
                shopping_list_id=sl.id,
                product_id=uuid.UUID(it["product_id"]),
                quantity=max(1, int(it.get("quantity", 1))),
            )
    return Response({"id": str(sl.id), "store_id": str(sl.store_id), "title": sl.title, "status": sl.status}, status=status.HTTP_201_CREATED)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def submit_shopping_list_view(request, list_id):
    with transaction.atomic():
        sl = ShoppingList.objects.select_for_update().filter(id=list_id, user_id=request.user.id).first()
        if not sl:
            return Response({"detail": "Shopping list not found"}, status=status.HTTP_404_NOT_FOUND)
        if sl.status != "draft":
            existing_pk = PickupRequest.objects.filter(shopping_list_id=sl.id).first()
            if existing_pk:
                return Response({"pickup_request_id": str(existing_pk.id), "status": existing_pk.status})
            return Response({"detail": "Shopping list already submitted"}, status=status.HTTP_409_CONFLICT)

        items = list(ShoppingListItem.objects.filter(shopping_list_id=sl.id))
        total = Decimal("0.00")
        pk = PickupRequest.objects.create(
            shopping_list_id=sl.id,
            user_id=request.user.id,
            store_id=sl.store_id,
            status="submitted",
            estimated_total=total,
            status_history_json=json.dumps([{"status": "submitted"}]),
        )
        for it in items:
            pr = PriceRecord.objects.filter(store_id=sl.store_id, product_id=it.product_id).first()
            prod = Product.objects.filter(id=it.product_id).first()
            unit_price = pr.selling_price if pr else (prod.unit_price if prod else Decimal("0.00"))
            total += unit_price * it.quantity
            PickupRequestItem.objects.create(
                pickup_request_id=pk.id,
                product_id=it.product_id,
                requested_qty=it.quantity,
                unit_price=unit_price,
            )
        pk.estimated_total = total
        pk.save(update_fields=["estimated_total"])
        sl.status = "submitted"
        sl.save(update_fields=["status"])
    return Response({"pickup_request_id": str(pk.id), "status": pk.status, "estimated_total": float(pk.estimated_total)}, status=status.HTTP_201_CREATED)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def customer_pickups_view(request):
    rows = PickupRequest.objects.filter(user_id=request.user.id).order_by("-created_at")[:30]
    return Response(
        [
            {
                "id": str(p.id),
                "store_id": str(p.store_id),
                "status": p.status,
                "estimated_total": float(p.estimated_total),
                "created_at": p.created_at.isoformat() if p.created_at else None,
            }
            for p in rows
        ]
    )


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def customer_notifications_view(request):
    rows = Notification.objects.filter(user_id=request.user.id, target_role="customer").order_by("-created_at")[:40]
    return Response(
        [
            {
                "id": str(n.id),
                "category": n.category,
                "title": n.title,
                "message": n.message,
                "is_read": n.is_read,
                "is_demo": n.is_demo,
                "created_at": n.created_at.isoformat() if n.created_at else None,
            }
            for n in rows
        ]
    )


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def mark_all_notifications_read_view(request):
    Notification.objects.filter(user_id=request.user.id, is_read=False).update(is_read=True)
    return Response({"status": "ok"})
