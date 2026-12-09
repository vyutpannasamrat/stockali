"""Supplier Order Portal DRF views (SUP-01): view & fulfill retailer restock orders."""
from __future__ import annotations

import json
from datetime import date

from django.db import transaction
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from core.auth import require_roles
from core.models import AuditLog, Product, RestockRecord, Store


@api_view(["GET"])
@permission_classes([IsAuthenticated, require_roles("supplier", "retailer", "admin")])
def supplier_orders_list_view(request):
    rows = list(RestockRecord.objects.order_by("-created_at")[:100])
    smap = {s.id: s.name for s in Store.objects.filter(id__in={r.store_id for r in rows})}
    pmap = {p.id: p for p in Product.objects.filter(id__in={r.product_id for r in rows})}
    orders = [
        {
            "id": str(r.id),
            "store_id": str(r.store_id),
            "store_name": smap.get(r.store_id, "Store"),
            "product_id": str(r.product_id),
            "product_name": pmap[r.product_id].name if r.product_id in pmap else "SKU",
            "sku": pmap[r.product_id].sku if r.product_id in pmap else "",
            "ordered_qty": r.ordered_qty,
            "planned_restock_date": r.planned_restock_date.isoformat() if r.planned_restock_date else None,
            "actual_restock_date": r.actual_restock_date.isoformat() if r.actual_restock_date else None,
            "supplier_confirmed": r.supplier_confirmed,
            "decision": r.decision,
            "outcome_notes": r.outcome_notes,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]
    return Response({"orders": orders, "total": len(orders)})


@api_view(["POST"])
@permission_classes([IsAuthenticated, require_roles("supplier", "admin")])
def supplier_order_decision_view(request, order_id):
    decision = (request.data.get("decision") or "").strip().lower()
    if decision not in ("accept", "accepted", "reject", "rejected", "dispatch", "dispatched", "delivered"):
        return Response({"detail": "Invalid supplier decision"}, status=status.HTTP_400_BAD_REQUEST)
    norm_map = {
        "accept": "accepted",
        "accepted": "accepted",
        "reject": "rejected",
        "rejected": "rejected",
        "dispatch": "dispatched",
        "dispatched": "dispatched",
        "delivered": "delivered",
    }
    norm = norm_map[decision]
    with transaction.atomic():
        rr = RestockRecord.objects.select_for_update().filter(id=order_id).first()
        if not rr:
            return Response({"detail": "Restock order not found"}, status=status.HTTP_404_NOT_FOUND)
        rr.decision = norm
        rr.supplier_confirmed = norm in ("accepted", "dispatched", "delivered")
        if norm == "delivered":
            rr.actual_restock_date = date.today()
        if request.data.get("outcome_notes") is not None:
            rr.outcome_notes = str(request.data["outcome_notes"])[:500]
        rr.save()
        AuditLog.objects.create(
            actor_username=request.user.username,
            actor_role=request.user.role,
            action=f"supplier.order.{norm}",
            target_type="restock_record",
            target_id=str(rr.id),
            details_json=json.dumps({"store_id": str(rr.store_id), "ordered_qty": rr.ordered_qty}),
        )
    return Response(
        {
            "id": str(rr.id),
            "decision": rr.decision,
            "supplier_confirmed": rr.supplier_confirmed,
            "actual_restock_date": rr.actual_restock_date.isoformat() if rr.actual_restock_date else None,
        }
    )
