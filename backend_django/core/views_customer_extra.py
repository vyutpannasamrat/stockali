"""Remaining B2C Customer Portal DRF views (Account anonymize, Notification read, Pickup cancel/sub, Shopping List edit/delete, Store profile)."""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

from django.db import transaction
from rest_framework import status
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from core.models import (
    CustomerProfile,
    Notification,
    PickupRequest,
    PickupRequestItem,
    RestockRequest,
    ShoppingList,
    ShoppingListItem,
    Store,
    StoreProduct,
    StoreVerification,
)


@api_view(["DELETE"])
@permission_classes([IsAuthenticated])
def customer_anonymize_account_view(request):
    prof = CustomerProfile.objects.filter(user_id=request.user.id).first()
    if prof:
        prof.email_verified = False
        prof.saved_locations_json = "[]"
        prof.saved_product_ids_json = "[]"
        prof.save()
    ShoppingList.objects.filter(user_id=request.user.id, status="draft").delete()
    return Response({"status": "anonymized", "user": request.user.username})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def customer_notification_read_view(request, notif_id):
    n = Notification.objects.filter(id=notif_id, user_id=request.user.id).first()
    if not n:
        return Response({"detail": "Notification not found"}, status=status.HTTP_404_NOT_FOUND)
    n.is_read = True
    n.save(update_fields=["is_read"])
    return Response({"id": str(n.id), "is_read": True})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def customer_pickup_cancel_view(request, pickup_id):
    with transaction.atomic():
        pk = PickupRequest.objects.select_for_update().filter(id=pickup_id, user_id=request.user.id).first()
        if not pk:
            return Response({"detail": "Pickup request not found"}, status=status.HTTP_404_NOT_FOUND)
        if pk.status in ("collected", "cancelled", "expired"):
            return Response({"detail": f"Cannot cancel pickup in status '{pk.status}'"}, status=status.HTTP_409_CONFLICT)
        if pk.stock_reserved and not pk.stock_released:
            for it in PickupRequestItem.objects.filter(pickup_request_id=pk.id):
                qty = int(it.confirmed_qty or it.requested_qty or 0)
                sp = StoreProduct.objects.select_for_update().filter(store_id=pk.store_id, product_id=it.product_id).first()
                if sp and qty > 0:
                    sp.reserved_stock = max(0, sp.reserved_stock - qty)
                    sp.save(update_fields=["reserved_stock", "updated_at"])
            pk.stock_released = True
            pk.stock_reserved = False
        pk.status = "cancelled"
        hist = json.loads(pk.status_history_json or "[]")
        hist.append({"status": "cancelled", "at": datetime.now(timezone.utc).isoformat()})
        pk.status_history_json = json.dumps(hist)
        pk.save()
    return Response({"id": str(pk.id), "status": pk.status})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def customer_substitution_response_view(request, pickup_id):
    pk = PickupRequest.objects.filter(id=pickup_id, user_id=request.user.id).first()
    if not pk:
        return Response({"detail": "Pickup request not found"}, status=status.HTTP_404_NOT_FOUND)
    accepted = bool(request.data.get("accept", True))
    item_id = request.data.get("item_id")
    qs = PickupRequestItem.objects.filter(pickup_request_id=pk.id, item_status="substitution_proposed")
    if item_id:
        qs = qs.filter(id=item_id)
    updated = qs.update(item_status="substitution_accepted" if accepted else "substitution_rejected")
    return Response({"pickup_id": str(pk.id), "updated": updated})


@api_view(["DELETE"])
@permission_classes([IsAuthenticated])
def customer_restock_cancel_view(request, req_id):
    rr = RestockRequest.objects.filter(id=req_id, user_id=request.user.id).first()
    if not rr:
        return Response({"detail": "Restock request not found"}, status=status.HTTP_404_NOT_FOUND)
    rr.status = "cancelled"
    rr.save(update_fields=["status"])
    return Response({"id": str(rr.id), "status": rr.status})


@api_view(["PATCH", "DELETE"])
@permission_classes([IsAuthenticated])
def customer_shopping_list_detail_view(request, list_id):
    sl = ShoppingList.objects.filter(id=list_id, user_id=request.user.id).first()
    if not sl:
        return Response({"detail": "Shopping list not found"}, status=status.HTTP_404_NOT_FOUND)
    if sl.status != "draft":
        return Response({"detail": "Only draft shopping lists can be modified or deleted"}, status=status.HTTP_409_CONFLICT)
    if request.method == "DELETE":
        ShoppingListItem.objects.filter(shopping_list_id=sl.id).delete()
        sl.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
    if "title" in request.data:
        sl.title = request.data["title"][:120]
        sl.save(update_fields=["title"])
    if "items" in request.data:
        ShoppingListItem.objects.filter(shopping_list_id=sl.id).delete()
        for it in request.data["items"]:
            ShoppingListItem.objects.create(shopping_list_id=sl.id, product_id=uuid.UUID(it["product_id"]), quantity=max(1, int(it.get("quantity", 1))))
    return Response({"id": str(sl.id), "title": sl.title, "status": sl.status})


@api_view(["DELETE"])
@permission_classes([IsAuthenticated])
def customer_shopping_list_item_delete_view(request, list_id, item_id):
    sl = ShoppingList.objects.filter(id=list_id, user_id=request.user.id, status="draft").first()
    if not sl:
        return Response({"detail": "Draft shopping list not found"}, status=status.HTTP_404_NOT_FOUND)
    deleted, _ = ShoppingListItem.objects.filter(id=item_id, shopping_list_id=sl.id).delete()
    if not deleted:
        return Response({"detail": "Item not found"}, status=status.HTTP_404_NOT_FOUND)
    return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(["GET"])
@authentication_classes([])
def customer_store_profile_view(request, store_id):
    st = Store.objects.filter(id=store_id, is_active=True).first()
    if not st:
        return Response({"detail": "Store not found"}, status=status.HTTP_404_NOT_FOUND)
    sv = StoreVerification.objects.filter(store_id=st.id).first()
    return Response(
        {
            "id": str(st.id),
            "name": st.name,
            "region": st.region,
            "store_type": st.store_type,
            "address": st.address,
            "operating_hours": sv.opening_hours if sv else st.operating_hours,
            "contact_phone": sv.contact_phone if sv else st.contact_phone,
            "pickup_policies": sv.pickup_policies if sv else "",
            "verification_status": sv.status if sv else "pending",
            "is_synthetic": st.is_synthetic,
        }
    )


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def customer_recent_searches_view(request):
    prof, _ = CustomerProfile.objects.get_or_create(user_id=request.user.id)
    try:
        priv = json.loads(prof.privacy_settings_json or "{}")
        if not isinstance(priv, dict):
            priv = {}
    except json.JSONDecodeError:
        priv = {}
    searches = priv.get("recent_searches", [])
    if not isinstance(searches, list):
        searches = []

    if request.method == "POST":
        q = (request.data.get("query") or "").strip()[:80]
        if not q:
            return Response({"detail": "query is required"}, status=status.HTTP_400_BAD_REQUEST)
        searches = [q] + [s for s in searches if s != q]
        searches = searches[:10]
        priv["recent_searches"] = searches
        prof.privacy_settings_json = json.dumps(priv)
        prof.save(update_fields=["privacy_settings_json", "updated_at"])
    return Response({"recent_searches": searches})
