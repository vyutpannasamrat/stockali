"""DRF API views preserving FastAPI JSON contracts across Auth, Stores, Products, Inventory, Forecasts, Admin & Observability."""
from __future__ import annotations

import json
import uuid
from datetime import timedelta

from django.conf import settings
from django.contrib.gis.db.models.functions import Distance
from django.contrib.gis.geos import Point
from django.contrib.gis.measure import D
from django.core.cache import cache
from django.db import connection, transaction
from django.db.models import Q
from rest_framework import status
from rest_framework.decorators import api_view, authentication_classes, permission_classes, throttle_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from core.auth import (
    create_access_token,
    get_accessible_store_ids,
    hash_password,
    has_store_access,
    require_roles,
    verify_password,
)
from core.models import (
    AuditLog,
    ModelExperiment,
    PickupRequest,
    PipelineRun,
    Product,
    Store,
    StoreProduct,
    StoreVerification,
    SupportRequest,
    User,
)
from core.tasks import expire_stale_pickups_task


@api_view(["GET"])
@authentication_classes([])
def root_view(request):
    return Response(
        {
            "service": "stockali-django-backend",
            "status": "ok",
            "data_note": "[SYNTHETIC] All data is synthetically generated for research purposes.",
        }
    )


@api_view(["GET"])
@authentication_classes([])
def health_view(request):
    pg_version = None
    postgis_version = None
    db_ok = False
    try:
        with connection.cursor() as cur:
            cur.execute("SELECT version()")
            pg_version = cur.fetchone()[0]
            cur.execute("SELECT PostGIS_Version()")
            postgis_version = cur.fetchone()[0]
            db_ok = True
    except Exception:
        db_ok = False

    redis_ok = False
    try:
        cache.set("stockali:django:health", "ok", timeout=10)
        redis_ok = cache.get("stockali:django:health") == "ok"
    except Exception:
        redis_ok = False

    return Response(
        {
            "status": "healthy" if db_ok else "degraded",
            "service": "stockali-django-backend",
            "version": "0.1.0",
            "environment": settings.ENVIRONMENT,
            "database": {
                "connected": db_ok,
                "version": pg_version,
                "postgis": postgis_version,
            },
            "redis": {"connected": redis_ok},
            "data_note": "[SYNTHETIC] All data is synthetically generated for research purposes.",
        }
    )


@api_view(["POST"])
@authentication_classes([])
@throttle_classes([ScopedRateThrottle])
def login_view(request):
    username = request.data.get("username") or request.POST.get("username")
    password = request.data.get("password") or request.POST.get("password")
    if not username or not password:
        return Response({"detail": "Username and password required"}, status=status.HTTP_400_BAD_REQUEST)

    user = User.objects.filter(username=username).first()
    if not user or not user.is_active or not verify_password(password, user.hashed_password):
        return Response({"detail": "Incorrect username or password"}, status=status.HTTP_401_UNAUTHORIZED)

    token = create_access_token(
        data={"sub": user.username, "role": user.role},
        expires_delta=timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
    )
    return Response(
        {
            "access_token": token,
            "token_type": "bearer",
            "role": user.role,
            "retailer_status": user.retailer_status,
            "username": user.username,
            "user_id": str(user.id),
        }
    )


login_view.cls.throttle_scope = "login"


@api_view(["POST"])
@authentication_classes([])
def register_view(request):
    username = (request.data.get("username") or "").strip()
    password = request.data.get("password") or ""
    role = request.data.get("role") or "customer"
    if role == "admin":
        return Response({"detail": "Administrator accounts cannot be self-registered"}, status=status.HTTP_403_FORBIDDEN)
    if len(username) < 3 or len(password) < 8 or not any(c.isalpha() for c in password) or not any(c.isdigit() for c in password):
        return Response({"detail": "Invalid username or password complexity"}, status=status.HTTP_422_UNPROCESSABLE_ENTITY)
    if User.objects.filter(username=username).exists():
        return Response({"detail": "Username already exists"}, status=status.HTTP_409_CONFLICT)

    user = User.objects.create(
        username=username,
        hashed_password=hash_password(password),
        role="supplier" if role == "supplier" else "customer",
        retailer_status="pending" if role == "retailer" else None,
        business_name=(request.data.get("business_name") or "").strip() or None,
        business_category=(request.data.get("business_category") or "").strip() or None,
        gst_number=(request.data.get("gst_number") or "").strip().upper() or None,
        contact_phone=(request.data.get("contact_phone") or "").strip() or None,
        city=(request.data.get("city") or "").strip() or None,
    )
    return Response(
        {
            "id": str(user.id),
            "username": user.username,
            "role": user.role,
            "retailer_status": user.retailer_status,
            "business_name": user.business_name,
            "city": user.city,
            "created_at": user.created_at.isoformat() if user.created_at else None,
        },
        status=status.HTTP_201_CREATED,
    )


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def me_view(request):
    u: User = request.user
    return Response(
        {
            "id": str(u.id),
            "username": u.username,
            "role": u.role,
            "retailer_status": u.retailer_status,
            "business_name": u.business_name,
            "business_category": u.business_category,
            "city": u.city,
            "created_at": u.created_at.isoformat() if u.created_at else None,
        }
    )


@api_view(["GET", "POST"])
def list_stores_view(request):
    if request.method == "POST":
        user = request.user
        if not user or not getattr(user, "is_authenticated", False):
            return Response({"detail": "Authentication credentials were not provided."}, status=status.HTTP_401_UNAUTHORIZED)
        if user.role not in ("retailer", "admin"):
            return Response({"detail": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)
        from core.views_retailer import create_retailer_store_view
        return create_retailer_store_view(request._request)
    lat = request.query_params.get("lat")
    lon = request.query_params.get("lon")
    radius_km = float(request.query_params.get("radius_km", 25))
    region = request.query_params.get("region")
    limit = min(500, max(1, int(request.query_params.get("limit", 100))))

    suspended_ids = StoreVerification.objects.filter(status="suspended").values_list("store_id", flat=True)
    qs = Store.objects.filter(is_active=True).exclude(id__in=suspended_ids)
    if region:
        qs = qs.filter(region=region)

    if lat is not None and lon is not None:
        pt = Point(float(lon), float(lat), srid=4326)
        qs = qs.filter(location__distance_lte=(pt, D(km=radius_km))).annotate(distance=Distance("location", pt)).order_by("distance")
    else:
        qs = qs.order_by("name")

    out = []
    for st in qs[:limit]:
        dist_km = round(st.distance.km, 2) if hasattr(st, "distance") and st.distance else None
        out.append(
            {
                "id": str(st.id),
                "name": st.name,
                "region": st.region,
                "store_type": st.store_type,
                "address": st.address,
                "latitude": st.latitude,
                "longitude": st.longitude,
                "distance_km": dist_km,
                "pickup_supported": st.pickup_supported,
                "is_synthetic": st.is_synthetic,
            }
        )
    return Response(out)


@api_view(["GET", "POST"])
def products_view(request):
    if request.method == "GET":
        q = (request.query_params.get("q") or "").strip()
        category = (request.query_params.get("category") or "").strip()
        limit = min(200, max(1, int(request.query_params.get("limit", 50))))
        offset = max(0, int(request.query_params.get("offset", 0)))

        qs = Product.objects.all()
        if q:
            qs = qs.filter(
                Q(name__icontains=q)
                | Q(sku__icontains=q)
                | Q(category__icontains=q)
                | Q(brand__icontains=q)
                | Q(barcode__icontains=q)
            )
        if category:
            qs = qs.filter(category=category)
        if request.query_params.get("new_arrivals") == "true":
            qs = qs.order_by("-created_at", "name")
        else:
            qs = qs.order_by("category", "name")

        rows = qs[offset : offset + limit]
        return Response(
            [
                {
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
                    "data_note": "[SYNTHETIC] Product catalog record.",
                }
                for p in rows
            ]
        )

    # POST requires retailer/admin
    user = request.user
    if not user or not getattr(user, "is_authenticated", False):
        return Response({"detail": "Authentication credentials were not provided."}, status=status.HTTP_401_UNAUTHORIZED)
    if user.role not in ("retailer", "admin"):
        return Response({"detail": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)

    store_id_raw = request.data.get("store_id")
    store_uuid = uuid.UUID(store_id_raw) if store_id_raw else None
    if store_uuid and not has_store_access(user, store_uuid):
        return Response({"detail": "Not authorized for target store"}, status=status.HTTP_403_FORBIDDEN)

    sku = (request.data.get("sku") or "").strip()
    if Product.objects.filter(sku=sku).exists():
        return Response({"detail": "SKU already exists"}, status=status.HTTP_409_CONFLICT)

    prod = Product.objects.create(
        sku=sku,
        name=request.data.get("name"),
        category=request.data.get("category", "Groceries"),
        description=request.data.get("description"),
        unit_price=request.data.get("unit_price"),
        unit_cost=request.data.get("unit_cost"),
        demand_pattern=request.data.get("demand_pattern", "regular"),
        owner_store_id=store_uuid,
        is_store_specific=store_uuid is not None,
        is_synthetic=True,
    )
    return Response(
        {
            "id": str(prod.id),
            "sku": prod.sku,
            "name": prod.name,
            "category": prod.category,
            "owner_store_id": str(prod.owner_store_id) if prod.owner_store_id else None,
            "is_store_specific": prod.is_store_specific,
        },
        status=status.HTTP_201_CREATED,
    )


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, require_roles("retailer", "staff", "admin")])
def retailer_stores_view(request):
    if request.method == "POST":
        if request.user.role not in ("retailer", "admin"):
            return Response({"detail": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)
        from core.views_retailer import create_retailer_store_view
        return create_retailer_store_view(request._request)
    accessible = get_accessible_store_ids(request.user)
    qs = Store.objects.all().order_by("name")
    if accessible is not None:
        qs = qs.filter(id__in=accessible)
    return Response(
        [
            {
                "id": str(st.id),
                "name": st.name,
                "region": st.region,
                "store_type": st.store_type,
                "address": st.address,
                "is_active": st.is_active,
            }
            for st in qs
        ]
    )


@api_view(["GET"])
@permission_classes([IsAuthenticated, require_roles("retailer", "staff", "admin")])
def store_inventory_view(request, store_id):
    if not has_store_access(request.user, store_id, permission="inventory"):
        return Response({"detail": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)
    rows = StoreProduct.objects.select_related("product").filter(store_id=store_id).order_by("product__name")[:200]
    return Response(
        [
            {
                "id": str(sp.id),
                "store_id": str(sp.store_id),
                "product_id": str(sp.product_id),
                "sku": sp.product.sku,
                "product_name": sp.product.name,
                "category": sp.product.category,
                "current_stock": sp.current_stock,
                "reserved_stock": sp.reserved_stock,
                "reorder_point": sp.reorder_point,
                "stock_status": "out_of_stock" if sp.current_stock == 0 else "low_stock" if sp.current_stock <= sp.reorder_point else "in_stock",
            }
            for sp in rows
        ]
    )


@api_view(["POST"])
@permission_classes([IsAuthenticated, require_roles("retailer", "admin")])
def trigger_pickup_expiry_view(request):
    return Response(expire_stale_pickups_task())


@api_view(["GET"])
@authentication_classes([])
def forecasts_compare_view(request):
    exps = ModelExperiment.objects.order_by("-evaluated_at")[:200]
    return Response(
        {
            "experiments": [
                {
                    "id": str(e.id),
                    "model_tier": e.model_tier,
                    "model_name": e.model_name,
                    "wape": e.wape,
                    "mase": e.mase,
                    "n_series": e.n_series,
                    "n_folds": e.n_folds,
                    "is_synthetic": e.is_synthetic,
                }
                for e in exps
            ],
            "data_note": "[SYNTHETIC]",
        }
    )


@api_view(["GET"])
@authentication_classes([])
def observability_status_view(request):
    spark_runs = PipelineRun.objects.filter(pipeline_name__startswith="spark_").order_by("-started_at")[:15]
    return Response(
        {
            "spark": {
                "engine": "apache-spark-4.3.0",
                "recent_runs_count": spark_runs.count(),
                "latest_run_status": spark_runs[0].status if spark_runs else "not_run_yet",
            },
            "celery": {"broker": "redis"},
        }
    )


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def customer_report_view(request):
    reason = (request.data.get("reason") or "").strip()
    details = (request.data.get("details") or "").strip()
    if len(reason) < 3 or len(details) < 5:
        return Response({"detail": "Reason and details are required"}, status=status.HTTP_422_UNPROCESSABLE_ENTITY)
    target_id = request.data.get("product_id") or request.data.get("store_id")
    target_type = "product" if request.data.get("product_id") else "store" if request.data.get("store_id") else "general"
    ticket = SupportRequest.objects.create(
        reporter_username=request.user.username,
        target_type=target_type,
        target_id=str(target_id) if target_id else None,
        subject=f"Listing/Store Report: {reason}",
        description=details,
        status="open",
    )
    AuditLog.objects.create(
        actor_username=request.user.username,
        actor_role=request.user.role,
        action="customer.listing_reported",
        target_type="support_request",
        target_id=str(ticket.id),
        details_json=json.dumps({"reason": reason}),
    )
    return Response({"id": str(ticket.id), "status": ticket.status}, status=status.HTTP_201_CREATED)
