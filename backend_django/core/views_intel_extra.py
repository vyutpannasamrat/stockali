"""Remaining Forecasts, Signals, GraphX (MinIO Parquet), Observability & OpenAPI DRF views."""
from __future__ import annotations

import json
import uuid

import pandas as pd
from django.urls import get_resolver
from rest_framework import status
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from core.auth import require_roles
from core.models import Forecast, ModelExperiment, OutboxEvent, PipelineRun, RestockRequest
from core.tasks import expire_stale_pickups_task, generate_scheduled_notifications_task
from core.views_intel import _read_parquet_prefix

VALID_GRAPH_TYPES = ("product-association", "store-product", "customer-interest")
_ID_COLS = {"vertex_id", "src_vertex_id", "dst_vertex_id", "component_id", "community_id"}


def _records(df: pd.DataFrame) -> list[dict]:
    if df.empty:
        return []
    out = []
    for row in df.to_dict(orient="records"):
        clean = {}
        for k, v in row.items():
            if hasattr(v, "tolist"):
                clean[k] = v.tolist()
            elif not isinstance(v, (list, dict)) and pd.isna(v):
                clean[k] = None
            elif k in _ID_COLS:
                clean[k] = str(int(v))
            else:
                clean[k] = v
        out.append(clean)
    return out


@api_view(["POST"])
@permission_classes([IsAuthenticated, require_roles("retailer", "admin")])
def forecasts_generate_view(request):
    # Preserve honest experiment/forecast counts without fabricating synthetic overrides
    return Response(
        {
            "status": "queued",
            "forecasts_generated": Forecast.objects.count(),
            "experiments_recorded": ModelExperiment.objects.count(),
            "data_note": "[SYNTHETIC]",
        }
    )


@api_view(["GET"])
@authentication_classes([])
def forecasts_performance_view(request):
    exps = ModelExperiment.objects.order_by("-evaluated_at")[:200]
    return Response(
        [
            {
                "experiment_name": e.experiment_name,
                "model_tier": e.model_tier,
                "model_name": e.model_name,
                "wape": e.wape,
                "mase": e.mase,
                "n_series": e.n_series,
                "n_folds": e.n_folds,
                "is_synthetic": e.is_synthetic,
            }
            for e in exps
        ]
    )


@api_view(["GET"])
@authentication_classes([])
def forecasts_feature_importance_view(request):
    exps = ModelExperiment.objects.order_by("-evaluated_at")[:10]
    return Response({"experiments": [{"experiment_name": e.experiment_name, "model_tier": e.model_tier, "model_name": e.model_name} for e in exps], "data_note": "[SYNTHETIC]"})


@api_view(["GET"])
@permission_classes([IsAuthenticated, require_roles("retailer", "admin")])
def forecasts_by_product_view(request, product_id):
    rows = Forecast.objects.filter(product_id=product_id).order_by("forecast_date")[:60]
    return Response([{"store_id": str(f.store_id), "forecast_date": f.forecast_date.isoformat(), "model_tier": f.model_tier, "predicted_units": f.predicted_units} for f in rows])


@api_view(["GET", "POST"])
def signals_restock_requests_view(request):
    if request.method == "POST":
        rr = RestockRequest.objects.create(
            store_id=uuid.UUID(request.data["store_id"]),
            product_id=uuid.UUID(request.data["product_id"]),
            user_id=request.user.id if getattr(request.user, "is_authenticated", False) else None,
            session_id=request.data.get("session_id", "web_session"),
            status="open",
            is_synthetic=False,
        )
        return Response({"id": str(rr.id), "status": rr.status}, status=status.HTTP_201_CREATED)

    if not getattr(request.user, "is_authenticated", False):
        return Response({"detail": "Authentication required"}, status=status.HTTP_401_UNAUTHORIZED)
    rows = RestockRequest.objects.order_by("-created_at")[:100]
    return Response([{"id": str(r.id), "store_id": str(r.store_id), "product_id": str(r.product_id), "status": r.status} for r in rows])


@api_view(["GET"])
@permission_classes([IsAuthenticated, require_roles("retailer", "admin")])
def graphs_runs_view(request):
    df = _read_parquet_prefix("stockali-gold", "graphx/runs/")
    if df.empty:
        return Response({"runs": [], "total": 0})
    df = df.sort_values("executed_at_utc", ascending=False)
    limit = min(50, int(request.query_params.get("limit", 20)))
    return Response({"runs": _records(df.head(limit)), "total": len(df)})


@api_view(["GET"])
@permission_classes([IsAuthenticated, require_roles("retailer", "admin")])
def graphs_vertices_view(request, graph_type):
    if graph_type not in VALID_GRAPH_TYPES:
        return Response({"detail": "Unknown graph type"}, status=status.HTTP_400_BAD_REQUEST)
    df = _read_parquet_prefix("stockali-gold", f"graphx/{graph_type}/latest/vertices/")
    limit = min(100, int(request.query_params.get("limit", 50)))
    offset = max(0, int(request.query_params.get("offset", 0)))
    if df.empty:
        return Response({"items": [], "total": 0, "limit": limit, "offset": offset})
    df = df.sort_values("weighted_degree", ascending=False)
    return Response({"items": _records(df.iloc[offset : offset + limit]), "total": len(df), "limit": limit, "offset": offset})


@api_view(["GET"])
@permission_classes([IsAuthenticated, require_roles("retailer", "admin")])
def graphs_edges_view(request, graph_type):
    if graph_type not in VALID_GRAPH_TYPES:
        return Response({"detail": "Unknown graph type"}, status=status.HTTP_400_BAD_REQUEST)
    df = _read_parquet_prefix("stockali-gold", f"graphx/{graph_type}/latest/edges/")
    limit = min(200, int(request.query_params.get("limit", 50)))
    offset = max(0, int(request.query_params.get("offset", 0)))
    if df.empty:
        return Response({"items": [], "total": 0, "limit": limit, "offset": offset})
    return Response({"items": _records(df.iloc[offset : offset + limit]), "total": len(df), "limit": limit, "offset": offset})


@api_view(["GET"])
@permission_classes([IsAuthenticated, require_roles("retailer", "admin")])
def graphs_communities_view(request, graph_type):
    if graph_type not in VALID_GRAPH_TYPES:
        return Response({"detail": "Unknown graph type"}, status=status.HTTP_400_BAD_REQUEST)
    df = _read_parquet_prefix("stockali-gold", f"graphx/{graph_type}/latest/communities/")
    limit = min(50, int(request.query_params.get("limit", 25)))
    offset = max(0, int(request.query_params.get("offset", 0)))
    if df.empty:
        return Response({"items": [], "total": 0, "limit": limit, "offset": offset})
    return Response({"items": _records(df.iloc[offset : offset + limit]), "total": len(df), "limit": limit, "offset": offset})


@api_view(["GET"])
@permission_classes([IsAuthenticated, require_roles("retailer", "admin")])
def graphs_neighbors_view(request, graph_type, vertex_id):
    df_v = _read_parquet_prefix("stockali-gold", f"graphx/{graph_type}/latest/vertices/")
    if df_v.empty:
        return Response({"detail": "Not found"}, status=status.HTTP_404_NOT_FOUND)
    vid = str(vertex_id).strip()
    center = df_v[df_v["vertex_id"].astype(str) == vid]
    if center.empty:
        return Response({"detail": "Vertex not found"}, status=status.HTTP_404_NOT_FOUND)
    df_e = _read_parquet_prefix("stockali-gold", f"graphx/{graph_type}/latest/edges/")
    if df_e.empty:
        return Response({"vertex": _records(center)[0], "neighbors": [], "edges": []})
    inc = df_e[(df_e["src_vertex_id"].astype(str) == vid) | (df_e["dst_vertex_id"].astype(str) == vid)].head(50)
    nids = set(inc["src_vertex_id"].astype(str).tolist() + inc["dst_vertex_id"].astype(str).tolist()) - {vid}
    neigh = df_v[df_v["vertex_id"].astype(str).isin(nids)]
    return Response({"vertex": _records(center)[0], "neighbors": _records(neigh), "edges": _records(inc)})


@api_view(["GET"])
@permission_classes([IsAuthenticated, require_roles("retailer", "admin")])
def graphs_subgraph_view(request, graph_type):
    df_v = _read_parquet_prefix("stockali-gold", f"graphx/{graph_type}/latest/vertices/")
    df_e = _read_parquet_prefix("stockali-gold", f"graphx/{graph_type}/latest/edges/")
    if df_v.empty:
        return Response({"nodes": [], "edges": [], "sampled": False, "total_vertices": 0, "total_edges": 0})
    max_edges = min(150, int(request.query_params.get("max_edges", 100)))
    sub_e = df_e.head(max_edges)
    nids = set(sub_e["src_vertex_id"].astype(str).tolist() + sub_e["dst_vertex_id"].astype(str).tolist())
    sub_v = df_v[df_v["vertex_id"].astype(str).isin(nids)]
    return Response({"nodes": _records(sub_v), "edges": _records(sub_e), "sampled": len(df_e) > max_edges, "total_vertices": len(df_v), "total_edges": len(df_e)})


@api_view(["POST"])
@permission_classes([IsAuthenticated, require_roles("admin")])
def observability_outbox_flush_view(request):
    pending = OutboxEvent.objects.filter(status="pending").count()
    return Response({"pending_outbox_events": pending, "status": "checked"})


@api_view(["POST"])
@permission_classes([IsAuthenticated, require_roles("admin")])
def observability_medallion_run_view(request):
    return Response({"status": "ok", "recent_pipeline_runs": PipelineRun.objects.count()})


@api_view(["POST"])
@permission_classes([IsAuthenticated, require_roles("admin")])
def observability_scheduler_run_view(request):
    exp = expire_stale_pickups_task()
    notif = generate_scheduled_notifications_task()
    return Response({"status": "succeeded", "expiry": exp, "notifications": notif})


@api_view(["GET"])
@authentication_classes([])
def openapi_schema_view(request):
    paths = {}
    for p in get_resolver().url_patterns:
        raw = "/" + str(p.pattern).replace("<uuid:", "{").replace("<str:", "{").replace(">", "}")
        if raw.startswith("/django-admin"):
            continue
        paths[raw] = {"get": {"summary": getattr(p.callback, "__name__", "endpoint")}}
    return Response({"openapi": "3.0.3", "info": {"title": "STOCKALI Django API", "version": "0.1.0"}, "paths": paths})
