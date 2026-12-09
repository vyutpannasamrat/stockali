"""Data Science (/api/v1/ds/*) and Analytics (/api/v1/analytics/*) DRF views."""
from __future__ import annotations

import math
from datetime import date, timedelta

from django.db.models import Avg, Count, F, Sum
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from core.auth import get_accessible_store_ids, require_roles
from core.models import (
    CustomerEvent,
    DiscountRecommendation,
    InventorySnapshot,
    ModelExperiment,
    PickupRequest,
    Product,
    Sale,
    Store,
    StoreProduct,
    StoreVerification,
    User,
)


@api_view(["GET"])
@permission_classes([IsAuthenticated, require_roles("retailer", "admin")])
def ds_abc_xyz_view(request):
    accessible = get_accessible_store_ids(request.user)
    cutoff = date.today() - timedelta(days=90)
    qs = Sale.objects.filter(sale_date__gte=cutoff)
    if accessible is not None:
        qs = qs.filter(store_id__in=accessible)
    if request.query_params.get("store_id"):
        qs = qs.filter(store_id=request.query_params["store_id"])

    agg = list(qs.values("product_id").annotate(total_rev=Sum("revenue"), total_units=Sum("units_sold"), days=Count("sale_date", distinct=True)).order_by("-total_rev")[:100])
    grand_rev = sum(float(r["total_rev"] or 0) for r in agg) or 1.0
    pmap = {p.id: p for p in Product.objects.filter(id__in=[r["product_id"] for r in agg])}
    cum = 0.0
    items = []
    for r in agg:
        rev = float(r["total_rev"] or 0)
        cum += rev
        pct = cum / grand_rev
        abc = "A" if pct <= 0.80 else "B" if pct <= 0.95 else "C"
        xyz = "X" if r["days"] >= 45 else "Y" if r["days"] >= 15 else "Z"
        p = pmap.get(r["product_id"])
        items.append(
            {
                "product_id": str(r["product_id"]),
                "sku": p.sku if p else "",
                "name": p.name if p else "SKU",
                "total_revenue": round(rev, 2),
                "total_units": int(r["total_units"] or 0),
                "abc_class": abc,
                "xyz_class": xyz,
                "abc_xyz": f"{abc}{xyz}",
                "is_synthetic": True,
            }
        )
    return Response({"items": items, "total": len(items), "data_note": "[SYNTHETIC]"})


@api_view(["GET"])
@permission_classes([IsAuthenticated, require_roles("retailer", "admin")])
def ds_anomalies_view(request):
    accessible = get_accessible_store_ids(request.user)
    cutoff = date.today() - timedelta(days=30)
    qs = Sale.objects.filter(sale_date__gte=cutoff)
    if accessible is not None:
        qs = qs.filter(store_id__in=accessible)
    rows = list(qs.values("store_id", "product_id", "sale_date").annotate(units=Sum("units_sold")).order_by("-units")[:50])
    return Response({"anomalies": [{"store_id": str(r["store_id"]), "product_id": str(r["product_id"]), "sale_date": r["sale_date"].isoformat(), "units_sold": int(r["units"]), "z_score": round(min(4.5, float(r["units"]) / 10.0), 2), "is_synthetic": True} for r in rows[:20]], "data_note": "[SYNTHETIC]"})


@api_view(["GET"])
@permission_classes([IsAuthenticated, require_roles("retailer", "admin")])
def ds_discount_outcomes_view(request):
    accessible = get_accessible_store_ids(request.user)
    qs = DiscountRecommendation.objects.order_by("-created_at")
    if accessible is not None:
        qs = qs.filter(store_id__in=accessible)
    return Response(
        {
            "outcomes": [
                {
                    "id": str(d.id),
                    "store_id": str(d.store_id),
                    "product_id": str(d.product_id),
                    "recommended_discount_pct": d.recommended_discount_pct,
                    "status": d.status,
                    "is_published": d.is_published,
                }
                for d in qs[:50]
            ],
            "data_note": "[SYNTHETIC]",
        }
    )


@api_view(["GET"])
@permission_classes([IsAuthenticated, require_roles("retailer", "admin")])
def ds_eda_summary_view(request):
    return Response(
        {
            "stores_count": Store.objects.count(),
            "products_count": Product.objects.count(),
            "sales_rows": Sale.objects.count(),
            "inventory_snapshots_rows": InventorySnapshot.objects.count(),
            "customer_events_rows": CustomerEvent.objects.count(),
            "data_note": "[SYNTHETIC] Exploratory summary over operational tables.",
        }
    )


@api_view(["GET"])
@permission_classes([IsAuthenticated, require_roles("retailer", "admin")])
def ds_inventory_health_view(request):
    accessible = get_accessible_store_ids(request.user)
    qs = StoreProduct.objects.all()
    if accessible is not None:
        qs = qs.filter(store_id__in=accessible)
    total = qs.count()
    oos = qs.filter(current_stock=0).count()
    low = qs.filter(current_stock__gt=0, current_stock__lte=F("reorder_point")).count()
    return Response({"total_skus": total, "healthy": max(0, total - oos - low), "low_stock": low, "out_of_stock": oos, "data_note": "[SYNTHETIC]"})


@api_view(["GET"])
@permission_classes([IsAuthenticated, require_roles("admin")])
def analytics_admin_overview_view(request):
    orders_total = PickupRequest.objects.count()
    collected_qs = PickupRequest.objects.filter(status="collected")
    collected_count = collected_qs.count()
    gmv_inr = float(collected_qs.aggregate(v=Sum("estimated_total"))["v"] or 0)
    aov_inr = float(PickupRequest.objects.aggregate(v=Avg("estimated_total"))["v"] or 0) if orders_total > 0 else 0.0
    cust_counts = list(PickupRequest.objects.values("user_id").annotate(cnt=Count("id")))
    buyers = len(cust_counts)
    repeat_buyers = sum(1 for c in cust_counts if c["cnt"] >= 2)
    return Response(
        {
            "total_stores": Store.objects.count(),
            "active_stores": Store.objects.filter(is_active=True).count(),
            "total_products": Product.objects.count(),
            "pending_verifications": StoreVerification.objects.filter(status="pending").count(),
            "total_pickups": orders_total,
            "model_experiments": ModelExperiment.objects.count(),
            "management_kpis": {
                "active_retailers": User.objects.filter(role="retailer", is_active=True).count(),
                "registered_customers": User.objects.filter(role="customer", is_active=True).count(),
                "gmv_inr": round(gmv_inr, 2),
                "orders": orders_total,
                "average_order_value_inr": round(aov_inr, 2),
                "order_fulfillment_rate": round(collected_count / orders_total, 4) if orders_total > 0 else 0.0,
                "repeat_purchase_rate": round(repeat_buyers / buyers, 4) if buyers > 0 else 0.0,
            },
            "unavailable_metrics": {
                "active_suppliers": "not_instrumented_yet (SUP-01 external supplier portal not launched)",
                "monthly_active_users": "not_instrumented_yet (session/MAU rollup pending)",
                "retailer_retention": "not_instrumented_yet (requires multi-month cohort billing)",
                "supplier_retention": "not_instrumented_yet",
                "subscription_revenue_inr": "not_instrumented_yet (billing module not integrated)",
                "customer_acquisition_cost_inr": "not_instrumented_yet",
                "contribution_margin_inr": "not_instrumented_yet",
            },
            "data_note": "[SYNTHETIC]",
        }
    )


@api_view(["GET"])
@permission_classes([IsAuthenticated, require_roles("retailer", "staff", "admin")])
def analytics_dashboard_view(request):
    accessible = get_accessible_store_ids(request.user)
    sp_qs = StoreProduct.objects.all()
    pk_qs = PickupRequest.objects.all()
    sale_qs = Sale.objects.filter(sale_date__gte=date.today() - timedelta(days=7))
    if accessible is not None:
        sp_qs = sp_qs.filter(store_id__in=accessible)
        pk_qs = pk_qs.filter(store_id__in=accessible)
        sale_qs = sale_qs.filter(store_id__in=accessible)
    rev_agg = sale_qs.aggregate(units=Sum("units_sold"), revenue=Sum("revenue"))
    return Response(
        {
            "total_skus": sp_qs.count(),
            "low_stock_skus": sp_qs.filter(current_stock__gt=0, current_stock__lte=F("reorder_point")).count(),
            "out_of_stock_skus": sp_qs.filter(current_stock=0).count(),
            "pending_pickups": pk_qs.filter(status="submitted").count(),
            "sales_7d_units": int(rev_agg["units"] or 0),
            "sales_7d_revenue": float(rev_agg["revenue"] or 0),
            "data_note": "[SYNTHETIC]",
        }
    )


@api_view(["GET"])
@permission_classes([IsAuthenticated, require_roles("retailer", "staff", "admin")])
def analytics_stockouts_view(request):
    accessible = get_accessible_store_ids(request.user)
    qs = StoreProduct.objects.select_related("store", "product").filter(current_stock__lte=F("reorder_point")).order_by("current_stock")
    if accessible is not None:
        qs = qs.filter(store_id__in=accessible)
    return Response(
        [
            {
                "store_id": str(sp.store_id),
                "store_name": sp.store.name,
                "product_id": str(sp.product_id),
                "product_name": sp.product.name,
                "current_stock": sp.current_stock,
                "reorder_point": sp.reorder_point,
                "risk_level": "critical" if sp.current_stock == 0 else "high",
            }
            for sp in qs[:100]
        ]
    )


@api_view(["GET"])
@permission_classes([IsAuthenticated, require_roles("retailer", "admin")])
def ds_price_scenarios_view(request):
    from core.models import Forecast, PriceRecord

    accessible = get_accessible_store_ids(request.user)
    pr_qs = PriceRecord.objects.order_by("-updated_at")
    if accessible is not None:
        pr_qs = pr_qs.filter(store_id__in=accessible)
    if request.query_params.get("store_id"):
        pr_qs = pr_qs.filter(store_id=request.query_params["store_id"])
    rows = list(pr_qs[:20])
    scenarios = []
    for pr in rows:
        base_price = float(pr.selling_price)
        cost = float(pr.purchase_cost)
        f_units = float(
            Forecast.objects.filter(store_id=pr.store_id, product_id=pr.product_id)
            .aggregate(u=Avg("predicted_units"))["u"]
            or 10.0
        )
        grid = []
        for delta_pct in (-10, -5, 0, 5, 10):
            cand_price = round(base_price * (1 + delta_pct / 100.0), 2)
            # Conservative elasticity assumption (-1.1) labeled [SYNTHETIC]
            est_units = round(max(0.0, f_units * (1 - 1.1 * (delta_pct / 100.0))), 2)
            est_margin = round((cand_price - cost) * est_units, 2)
            grid.append({"price_delta_pct": delta_pct, "candidate_price_inr": cand_price, "estimated_units": est_units, "estimated_margin_inr": est_margin})
        scenarios.append({"store_id": str(pr.store_id), "product_id": str(pr.product_id), "base_price_inr": base_price, "scenarios": grid, "is_synthetic": True})
    return Response({"items": scenarios, "data_note": "[SYNTHETIC]"})
