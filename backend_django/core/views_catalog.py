"""Catalog, Stores (PostGIS), Inventory, Sales & Analytics DRF views."""
from __future__ import annotations

import uuid
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.gis.db.models.functions import Distance
from django.contrib.gis.geos import Point
from django.contrib.gis.measure import D
from django.db import transaction
from django.db.models import Count, F, Q, Sum
from django.http import HttpResponse
from rest_framework import status
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from core.auth import get_accessible_store_ids, has_store_access, require_roles
from core.models import (
    CustomerEvent,
    InventorySnapshot,
    PriceRecord,
    Product,
    ReplenishmentRecommendation,
    Sale,
    StockMovement,
    Store,
    StoreProduct,
    StoreVerification,
)


def _stock_status(sp: StoreProduct) -> str:
    if sp.current_stock <= 0:
        return "out_of_stock"
    if sp.current_stock <= sp.reorder_point:
        return "low_stock"
    return "in_stock"


@api_view(["GET"])
@authentication_classes([])
def stores_geojson_view(request):
    lat = request.query_params.get("lat")
    lon = request.query_params.get("lon")
    radius_km = float(request.query_params.get("radius_km", 25))
    suspended_ids = StoreVerification.objects.filter(status="suspended").values_list("store_id", flat=True)
    qs = Store.objects.filter(is_active=True).exclude(id__in=suspended_ids)
    if lat is not None and lon is not None:
        pt = Point(float(lon), float(lat), srid=4326)
        qs = qs.filter(location__distance_lte=(pt, D(km=radius_km)))
    features = [
        {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [st.longitude, st.latitude]},
            "properties": {
                "id": str(st.id),
                "name": st.name,
                "region": st.region,
                "store_type": st.store_type,
                "address": st.address,
                "pickup_supported": st.pickup_supported,
            },
        }
        for st in qs[:500]
    ]
    return Response({"type": "FeatureCollection", "features": features, "data_note": "[SYNTHETIC]"})


@api_view(["GET"])
@authentication_classes([])
def store_detail_view(request, store_id):
    st = Store.objects.filter(id=store_id, is_active=True).first()
    if not st:
        return Response({"detail": "Store not found"}, status=status.HTTP_404_NOT_FOUND)
    return Response(
        {
            "id": str(st.id),
            "name": st.name,
            "region": st.region,
            "store_type": st.store_type,
            "address": st.address,
            "operating_hours": st.operating_hours,
            "contact_phone": st.contact_phone,
            "latitude": st.latitude,
            "longitude": st.longitude,
            "pickup_supported": st.pickup_supported,
            "is_synthetic": st.is_synthetic,
        }
    )


@api_view(["GET"])
@authentication_classes([])
def store_public_inventory_view(request, store_id):
    st = Store.objects.filter(id=store_id, is_active=True).first()
    if not st:
        return Response({"detail": "Store not found"}, status=status.HTTP_404_NOT_FOUND)
    rows = StoreProduct.objects.select_related("product").filter(store_id=store_id, is_active=True).order_by("product__name")[:200]
    return Response(
        [
            {
                "product_id": str(sp.product_id),
                "sku": sp.product.sku,
                "name": sp.product.name,
                "category": sp.product.category,
                "unit_price": float(sp.product.unit_price),
                "demand_pattern": sp.product.demand_pattern,
                "current_stock": sp.current_stock,
                "stock_status": _stock_status(sp),
                "is_synthetic": sp.is_synthetic,
            }
            for sp in rows
        ]
    )


@api_view(["GET"])
@authentication_classes([])
def product_categories_view(request):
    cats = list(Product.objects.values_list("category", flat=True).distinct().order_by("category"))
    return Response(cats)


@api_view(["GET"])
@authentication_classes([])
def product_autocomplete_view(request):
    q = (request.query_params.get("q") or "").strip()
    if not q:
        return Response([])
    rows = Product.objects.filter(Q(name__icontains=q) | Q(brand__icontains=q) | Q(sku__icontains=q)).order_by("name")[:10]
    return Response([{"id": str(p.id), "name": p.name, "sku": p.sku, "category": p.category} for p in rows])


@api_view(["GET"])
@authentication_classes([])
def popular_searches_view(request):
    rows = (
        CustomerEvent.objects.filter(event_type__in=["search", "oos_search"], product_id__isnull=False)
        .values("product_id")
        .annotate(count=Count("id"))
        .order_by("-count")[:10]
    )
    pmap = {p.id: p.name for p in Product.objects.filter(id__in=[r["product_id"] for r in rows])}
    return Response([{"query": pmap.get(r["product_id"], "SKU"), "count": r["count"]} for r in rows])


@api_view(["GET"])
@authentication_classes([])
def product_compare_view(request):
    product_id = (request.query_params.get("product_id") or "").strip()
    product_ids = (request.query_params.get("product_ids") or "").strip()
    q = (request.query_params.get("q") or "").strip()
    category = (request.query_params.get("category") or "").strip()
    lat = request.query_params.get("lat")
    lon = request.query_params.get("lon")
    radius_km = float(request.query_params.get("radius_km", 25))
    sort_by = request.query_params.get("sort_by", "distance")

    prod_qs = Product.objects.all()
    if product_id:
        prod_qs = prod_qs.filter(id=product_id)
    elif product_ids:
        prod_qs = prod_qs.filter(id__in=[p.strip() for p in product_ids.split(",") if p.strip()])
    if q:
        prod_qs = prod_qs.filter(Q(name__icontains=q) | Q(sku__icontains=q) | Q(brand__icontains=q))
    if category:
        prod_qs = prod_qs.filter(category=category)
    prod_ids = list(prod_qs.values_list("id", flat=True)[:25])
    if not prod_ids:
        return Response([])

    suspended_ids = set(StoreVerification.objects.filter(status="suspended").values_list("store_id", flat=True))
    sp_qs = StoreProduct.objects.select_related("store", "product").filter(product_id__in=prod_ids, store__is_active=True).exclude(store_id__in=suspended_ids)
    pt = Point(float(lon), float(lat), srid=4326) if (lat is not None and lon is not None) else None

    results = []
    for sp in sp_qs[:100]:
        dist_km = round(sp.store.location.distance(pt) * 111.0, 2) if pt and sp.store.location else None
        if pt and dist_km is not None and dist_km > radius_km:
            continue
        pr = PriceRecord.objects.filter(store_id=sp.store_id, product_id=sp.product_id).first()
        price = float(pr.selling_price) if pr else float(sp.product.unit_price)
        results.append(
            {
                "product_id": str(sp.product_id),
                "product_name": sp.product.name,
                "sku": sp.product.sku,
                "store_id": str(sp.store_id),
                "store_name": sp.store.name,
                "price": price,
                "current_stock": sp.current_stock,
                "stock_status": _stock_status(sp),
                "distance_km": dist_km,
            }
        )

    if sort_by == "price":
        results.sort(key=lambda r: r["price"])
    elif sort_by == "availability":
        results.sort(key=lambda r: r["current_stock"], reverse=True)
    elif pt:
        results.sort(key=lambda r: r["distance_km"] if r["distance_km"] is not None else 9999)
    return Response(results)


@api_view(["GET"])
@authentication_classes([])
def product_detail_view(request, product_id):
    p = Product.objects.filter(id=product_id).first()
    if not p:
        return Response({"detail": "Product not found"}, status=status.HTTP_404_NOT_FOUND)
    lat = request.query_params.get("lat")
    lon = request.query_params.get("lon")
    pt = Point(float(lon), float(lat), srid=4326) if (lat is not None and lon is not None) else None
    suspended_ids = set(StoreVerification.objects.filter(status="suspended").values_list("store_id", flat=True))
    sps = StoreProduct.objects.select_related("store").filter(product_id=p.id, store__is_active=True).exclude(store_id__in=suspended_ids)[:50]
    avail = []
    for sp in sps:
        pr = PriceRecord.objects.filter(store_id=sp.store_id, product_id=p.id).first()
        dist_km = round(sp.store.location.distance(pt) * 111.0, 2) if pt and sp.store.location else None
        avail.append(
            {
                "store_id": str(sp.store_id),
                "store_name": sp.store.name,
                "region": sp.store.region,
                "address": sp.store.address,
                "current_stock": sp.current_stock,
                "stock_status": _stock_status(sp),
                "selling_price": float(pr.selling_price) if pr else float(p.unit_price),
                "distance_km": dist_km,
            }
        )
    return Response(
        {
            "product": {
                "id": str(p.id),
                "sku": p.sku,
                "name": p.name,
                "category": p.category,
                "description": p.description,
                "unit_price": float(p.unit_price),
                "unit_cost": float(p.unit_cost),
                "demand_pattern": p.demand_pattern,
                "owner_store_id": str(p.owner_store_id) if p.owner_store_id else None,
                "is_store_specific": p.is_store_specific,
                "is_synthetic": p.is_synthetic,
            },
            "availability": avail,
            "data_note": "[SYNTHETIC]",
        }
    )


@api_view(["GET"])
@permission_classes([IsAuthenticated, require_roles("retailer", "staff", "admin")])
def inventory_health_view(request):
    accessible = get_accessible_store_ids(request.user, permission="inventory")
    qs = StoreProduct.objects.all()
    if accessible is not None:
        qs = qs.filter(store_id__in=accessible)
    total = qs.count()
    oos = qs.filter(current_stock=0).count()
    low = qs.filter(current_stock__gt=0, current_stock__lte=F("reorder_point")).count()
    healthy = max(0, total - oos - low)
    return Response({"total_skus": total, "healthy": healthy, "low_stock": low, "out_of_stock": oos, "data_note": "[SYNTHETIC]"})


@api_view(["PUT", "PATCH"])
@permission_classes([IsAuthenticated, require_roles("retailer", "staff", "admin")])
def update_inventory_view(request, store_id, product_id):
    if not has_store_access(request.user, store_id, permission="inventory"):
        return Response({"detail": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)
    new_stock = request.data.get("current_stock")
    if new_stock is None or int(new_stock) < 0:
        return Response({"detail": "current_stock must be >= 0"}, status=status.HTTP_422_UNPROCESSABLE_ENTITY)
    with transaction.atomic():
        sp = StoreProduct.objects.select_for_update().filter(store_id=store_id, product_id=product_id).first()
        if not sp:
            return Response({"detail": "StoreProduct not found"}, status=status.HTTP_404_NOT_FOUND)
        delta = int(new_stock) - sp.current_stock
        sp.current_stock = int(new_stock)
        sp.save(update_fields=["current_stock", "updated_at"])
        StockMovement.objects.create(
            store_id=store_id,
            product_id=product_id,
            movement_type="adjustment",
            quantity_delta=delta,
            reason="Manual inventory adjustment (Django)",
            created_by=request.user.username,
        )
    return Response({"store_id": str(store_id), "product_id": str(product_id), "current_stock": sp.current_stock, "stock_status": _stock_status(sp)})


@api_view(["POST"])
@permission_classes([IsAuthenticated, require_roles("retailer", "staff", "admin")])
def record_sale_view(request):
    store_id = uuid.UUID(request.data["store_id"])
    product_id = uuid.UUID(request.data["product_id"])
    units = int(request.data.get("units_sold", 1))
    if units <= 0:
        return Response({"detail": "units_sold must be > 0"}, status=status.HTTP_422_UNPROCESSABLE_ENTITY)
    if not has_store_access(request.user, store_id, permission="inventory"):
        return Response({"detail": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)

    with transaction.atomic():
        sp = StoreProduct.objects.select_for_update().filter(store_id=store_id, product_id=product_id).first()
        if not sp:
            return Response({"detail": "StoreProduct not found"}, status=status.HTTP_404_NOT_FOUND)
        if sp.current_stock - sp.reserved_stock < units:
            return Response({"detail": "Insufficient sellable stock"}, status=status.HTTP_409_CONFLICT)
        prod = Product.objects.get(id=product_id)
        price = Decimal(str(request.data.get("price") or prod.unit_price))
        sp.current_stock -= units
        sp.save(update_fields=["current_stock", "updated_at"])
        sale = Sale.objects.create(
            store_id=store_id,
            product_id=product_id,
            sale_date=date.today(),
            units_sold=units,
            revenue=price * units,
            price=price,
            is_promo=bool(request.data.get("is_promo", False)),
            is_synthetic=False,
        )
    return Response({"id": str(sale.id), "units_sold": sale.units_sold, "revenue": float(sale.revenue)}, status=status.HTTP_201_CREATED)


@api_view(["GET"])
@permission_classes([IsAuthenticated, require_roles("retailer", "staff", "admin")])
def store_sales_view(request, store_id):
    if not has_store_access(request.user, store_id):
        return Response({"detail": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)
    days = int(request.query_params.get("days", 30))
    cutoff = date.today() - timedelta(days=days)
    qs = Sale.objects.filter(store_id=store_id, sale_date__gte=cutoff)
    if request.query_params.get("product_id"):
        qs = qs.filter(product_id=request.query_params["product_id"])
    rows = qs.values("sale_date").annotate(units_sold=Sum("units_sold"), revenue=Sum("revenue")).order_by("sale_date")
    return Response([{"sale_date": r["sale_date"].isoformat(), "units_sold": int(r["units_sold"]), "revenue": float(r["revenue"])} for r in rows])


@api_view(["GET"])
@permission_classes([IsAuthenticated, require_roles("retailer", "staff", "admin")])
def inventory_snapshots_view(request, store_id):
    if not has_store_access(request.user, store_id, permission="inventory"):
        return Response({"detail": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)
    qs = InventorySnapshot.objects.filter(store_id=store_id).order_by("-snapshot_date")[:100]
    return Response(
        [
            {
                "id": str(s.id),
                "store_id": str(s.store_id),
                "product_id": str(s.product_id),
                "snapshot_date": s.snapshot_date.isoformat(),
                "closing_stock": s.closing_stock,
                "stock_out_flag": s.stock_out_flag,
            }
            for s in qs
        ]
    )


@api_view(["GET"])
@authentication_classes([])
def product_image_view(request, product_id):
    from pathlib import Path

    prod = Product.objects.filter(id=product_id).first()
    if not prod or not prod.image_url or not (prod.image_url.startswith("s3://") or prod.image_url.startswith("local://")):
        return Response({"detail": "Product image not found"}, status=status.HTTP_404_NOT_FOUND)
    blob = None
    if prod.image_url.startswith("local://"):
        rel = prod.image_url.replace("local://", "").lstrip("/").replace("..", "")
        p = Path("/app/private_uploads") / rel
        if p.exists():
            blob = p.read_bytes()
    if blob is None:
        return Response({"detail": "Product image unavailable"}, status=status.HTTP_404_NOT_FOUND)
    ext = prod.image_url.rsplit(".", 1)[-1].lower()
    mime = "image/png" if ext == "png" else "image/webp" if ext == "webp" else "image/jpeg"
    resp = HttpResponse(blob, content_type=mime)
    resp["X-Content-Type-Options"] = "nosniff"
    return resp


@api_view(["GET"])
@permission_classes([IsAuthenticated, require_roles("retailer", "staff", "admin")])
def analytics_replenishment_view(request):
    accessible = get_accessible_store_ids(request.user)
    qs = ReplenishmentRecommendation.objects.order_by("-created_at")
    if accessible is not None:
        qs = qs.filter(store_id__in=accessible)
    if request.query_params.get("store_id"):
        qs = qs.filter(store_id=request.query_params["store_id"])
    if request.query_params.get("only_reorder") == "true":
        qs = qs.filter(suggested_reorder_qty__gt=0)
    return Response(
        [
            {
                "id": str(r.id),
                "store_id": str(r.store_id),
                "product_id": str(r.product_id),
                "current_stock": r.current_stock,
                "forecast_demand_lead_time": r.forecast_demand_lead_time,
                "suggested_reorder_qty": r.suggested_reorder_qty,
                "risk_level": r.risk_level,
                "explanation": r.explanation,
                "is_synthetic": r.is_synthetic,
            }
            for r in qs[:100]
        ]
    )
