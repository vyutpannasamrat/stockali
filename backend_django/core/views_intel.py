"""Admin Governance, Signals, Forecasts, Data Science, MinIO GraphX & Spark Observability DRF views."""
from __future__ import annotations

import io
import json
import uuid

import boto3
import pandas as pd
from botocore.client import Config
from django.conf import settings
from django.db import transaction
from django.db.models import Count, F, Sum
from rest_framework import status
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from core.auth import has_store_access, require_roles
from core.models import (
    AuditLog,
    CustomerEvent,
    DataLineage,
    DataQualityCheck,
    DeadLetterEvent,
    Forecast,
    OutboxEvent,
    PipelineRun,
    Product,
    Sale,
    Store,
    StoreProduct,
    StoreVerification,
    SupportRequest,
    User,
)


def _s3_client():
    return boto3.client(
        "s3",
        endpoint_url=settings.MINIO_ENDPOINT,
        aws_access_key_id=settings.MINIO_ROOT_USER,
        aws_secret_access_key=settings.MINIO_ROOT_PASSWORD,
        config=Config(signature_version="s3v4", connect_timeout=1, read_timeout=5, retries={"max_attempts": 1}),
        region_name="us-east-1",
    )


def _read_parquet_prefix(bucket: str, prefix: str) -> pd.DataFrame:
    try:
        s3 = _s3_client()
        resp = s3.list_objects_v2(Bucket=bucket, Prefix=prefix)
        keys = [o["Key"] for o in resp.get("Contents", []) if o["Key"].endswith(".parquet")]
        if not keys:
            return pd.DataFrame()
        frames = [pd.read_parquet(io.BytesIO(s3.get_object(Bucket=bucket, Key=k)["Body"].read())) for k in keys]
        return pd.concat(frames, ignore_index=True)
    except Exception:
        return pd.DataFrame()


@api_view(["GET"])
@permission_classes([IsAuthenticated, require_roles("admin")])
def admin_retailers_view(request):
    rows = User.objects.filter(retailer_status__isnull=False).order_by("-created_at")[:100]
    return Response(
        [
            {
                "id": str(u.id),
                "username": u.username,
                "role": u.role,
                "retailer_status": u.retailer_status,
                "business_name": u.business_name,
                "city": u.city,
                "created_at": u.created_at.isoformat() if u.created_at else None,
            }
            for u in rows
        ]
    )


@api_view(["POST"])
@permission_classes([IsAuthenticated, require_roles("admin")])
def admin_review_retailer_view(request, user_id):
    decision = request.data.get("decision")
    if decision not in ("approved", "rejected"):
        return Response({"detail": "Decision must be approved or rejected"}, status=status.HTTP_422_UNPROCESSABLE_ENTITY)
    with transaction.atomic():
        u = User.objects.select_for_update().filter(id=user_id).first()
        if not u:
            return Response({"detail": "User not found"}, status=status.HTTP_404_NOT_FOUND)
        u.retailer_status = decision
        u.role = "retailer" if decision == "approved" else "customer"
        u.save(update_fields=["retailer_status", "role"])
        AuditLog.objects.create(
            actor_username=request.user.username,
            actor_role=request.user.role,
            action=f"admin.retailer.{decision}",
            target_type="user",
            target_id=str(u.id),
            details_json=json.dumps({"note": request.data.get("note", "")}),
        )
    return Response({"id": str(u.id), "role": u.role, "retailer_status": u.retailer_status})


@api_view(["GET"])
@permission_classes([IsAuthenticated, require_roles("admin")])
def admin_verifications_view(request):
    qs = StoreVerification.objects.select_related("store").order_by("-updated_at")[:100]
    return Response(
        [
            {
                "store_id": str(sv.store_id),
                "store_name": sv.store.name,
                "status": sv.status,
                "business_category": sv.business_category,
                "verification_badge_note": sv.verification_badge_note,
            }
            for sv in qs
        ]
    )


@api_view(["POST"])
@permission_classes([IsAuthenticated, require_roles("admin")])
def admin_review_verification_view(request, store_id):
    decision = request.data.get("decision")
    with transaction.atomic():
        sv = StoreVerification.objects.select_for_update().filter(store_id=store_id).first()
        if not sv:
            return Response({"detail": "Verification not found"}, status=status.HTTP_404_NOT_FOUND)
        sv.status = decision
        sv.verification_badge_note = request.data.get("note") or sv.verification_badge_note
        sv.save(update_fields=["status", "verification_badge_note", "updated_at"])
        AuditLog.objects.create(
            actor_username=request.user.username,
            actor_role=request.user.role,
            action=f"admin.verification.{decision}",
            target_type="store_verification",
            target_id=str(store_id),
            details_json=json.dumps({"note": request.data.get("note", "")}),
        )
    return Response({"store_id": str(store_id), "status": sv.status})


@api_view(["GET"])
@permission_classes([IsAuthenticated, require_roles("admin")])
def admin_audit_logs_view(request):
    rows = AuditLog.objects.order_by("-created_at")[:100]
    return Response(
        [
            {
                "id": str(a.id),
                "actor_username": a.actor_username,
                "actor_role": a.actor_role,
                "action": a.action,
                "target_type": a.target_type,
                "target_id": a.target_id,
                "created_at": a.created_at.isoformat() if a.created_at else None,
            }
            for a in rows
        ]
    )


@api_view(["GET"])
@permission_classes([IsAuthenticated, require_roles("admin")])
def admin_support_view(request):
    rows = SupportRequest.objects.order_by("-created_at")[:100]
    return Response(
        [
            {
                "id": str(s.id),
                "reporter_username": s.reporter_username,
                "target_type": s.target_type,
                "target_id": s.target_id,
                "subject": s.subject,
                "status": s.status,
                "created_at": s.created_at.isoformat() if s.created_at else None,
            }
            for s in rows
        ]
    )


@api_view(["GET", "POST"])
@authentication_classes([])
def signals_events_view(request):
    if request.method == "POST":
        from django.utils import timezone as dj_tz
        raw_pid = request.data.get("product_id")
        if not raw_pid:
            return Response({"detail": "product_id is required"}, status=status.HTTP_400_BAD_REQUEST)
        ev = CustomerEvent.objects.create(
            store_id=uuid.UUID(request.data["store_id"]) if request.data.get("store_id") else None,
            product_id=uuid.UUID(str(raw_pid)),
            session_id=request.data.get("session_id", "web_session"),
            event_type=request.data.get("event_type", "view"),
            event_date=dj_tz.now().date(),
            is_synthetic=False,
        )
        return Response({"id": str(ev.id), "event_type": ev.event_type}, status=status.HTTP_201_CREATED)

    rows = CustomerEvent.objects.values("event_type").annotate(count=Count("id"))
    by_type = {r["event_type"]: r["count"] for r in rows}
    return Response({"totals": by_type, "by_type": by_type, "data_note": "[SYNTHETIC]"})


@api_view(["GET"])
@permission_classes([IsAuthenticated, require_roles("retailer", "admin")])
def store_forecasts_view(request, store_id):
    if not has_store_access(request.user, store_id):
        return Response({"detail": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)
    qs = Forecast.objects.filter(store_id=store_id).order_by("forecast_date")
    if request.query_params.get("product_id"):
        qs = qs.filter(product_id=request.query_params["product_id"])
    if request.query_params.get("model_tier"):
        qs = qs.filter(model_tier=request.query_params["model_tier"])
    if request.query_params.get("model_name"):
        qs = qs.filter(model_name=request.query_params["model_name"])
    return Response(
        [
            {
                "forecast_date": f.forecast_date.isoformat(),
                "model_tier": f.model_tier,
                "model_name": f.model_name,
                "predicted_units": f.predicted_units,
                "confidence_lower": f.confidence_lower,
                "confidence_upper": f.confidence_upper,
                "is_synthetic": f.is_synthetic,
            }
            for f in qs[:60]
        ]
    )


@api_view(["GET"])
@permission_classes([IsAuthenticated, require_roles("retailer", "admin")])
def graphs_list_view(request):
    items = []
    for gtype in ("product-association", "store-product", "customer-interest"):
        df = _read_parquet_prefix("stockali-gold", f"graphx/{gtype}/latest/summary/")
        if df.empty:
            items.append({"graph_type": gtype, "available": False})
        else:
            rec = df.head(1).to_dict(orient="records")[0]
            rec["available"] = True
            items.append(rec)
    return Response({"graphs": items})


@api_view(["GET"])
@permission_classes([IsAuthenticated, require_roles("retailer", "admin")])
def graphs_summary_view(request, graph_type):
    df = _read_parquet_prefix("stockali-gold", f"graphx/{graph_type}/latest/summary/")
    if df.empty:
        return Response({"detail": f"No GraphX summary for {graph_type}"}, status=status.HTTP_404_NOT_FOUND)
    return Response({"summary": df.head(1).to_dict(orient="records")[0]})


@api_view(["GET"])
@authentication_classes([])
def spark_reconciliation_view(request):
    pg_agg = Sale.objects.aggregate(rows=Count("id"), units=Sum("units_sold"), rev=Sum("revenue"))
    spark_sales = _read_parquet_prefix("stockali-gold", "spark/daily_sales_by_store_product/")
    sp_rows = int(len(spark_sales)) if not spark_sales.empty else 0
    sp_units = int(spark_sales["units_sold"].sum()) if not spark_sales.empty and "units_sold" in spark_sales.columns else 0
    return Response(
        {
            "sales_reconciliation": {
                "available": not spark_sales.empty,
                "postgres_rows": int(pg_agg["rows"] or 0),
                "spark_gold_rows": sp_rows,
                "postgres_units_total": int(pg_agg["units"] or 0),
                "spark_units_total": sp_units,
                "units_match": int(pg_agg["units"] or 0) == sp_units,
            }
        }
    )
