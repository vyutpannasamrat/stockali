"""V3 Phase 3: Apache Spark GraphX Intelligence API endpoints (reads persisted MinIO Parquet)."""
from __future__ import annotations

import asyncio
import re
from typing import Any

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query

from app.core.security import require_roles
from app.lakehouse.storage import GOLD_BUCKET, read_all_parquet_in_prefix
from app.models import User

router = APIRouter()

VALID_GRAPH_TYPES = ("product-association", "store-product", "customer-interest")
_RUN_ID_RE = re.compile(r"^[a-zA-Z0-9_-]{8,64}$")


def _validate_graph_type(graph_type: str) -> str:
    if graph_type not in VALID_GRAPH_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid graph_type '{graph_type}'. Must be one of {VALID_GRAPH_TYPES}.",
        )
    return graph_type


def _base_prefix(graph_type: str, run_id: str | None = None) -> str:
    _validate_graph_type(graph_type)
    if run_id:
        if not _RUN_ID_RE.match(run_id):
            raise HTTPException(status_code=400, detail="Invalid run_id format.")
        return f"graphx/{graph_type}/runs/{run_id}"
    return f"graphx/{graph_type}/latest"


async def _read_graph_df(graph_type: str, sub: str, run_id: str | None = None) -> pd.DataFrame:
    prefix = f"{_base_prefix(graph_type, run_id)}/{sub}/"
    return await asyncio.to_thread(read_all_parquet_in_prefix, GOLD_BUCKET, prefix)


_ID_COLS = {"vertex_id", "src_vertex_id", "dst_vertex_id", "component_id", "community_id"}


def _records(df: pd.DataFrame) -> list[dict[str, Any]]:
    if df.empty:
        return []
    out = []
    for row in df.to_dict(orient="records"):
        clean = {}
        for k, v in row.items():
            if hasattr(v, "tolist"):
                clean[k] = v.tolist()
            elif pd.isna(v) if not isinstance(v, (list, dict)) else False:
                clean[k] = None
            elif k in _ID_COLS:
                clean[k] = str(int(v))
            else:
                clean[k] = v
        out.append(clean)
    return out


def _edge_weight_col(graph_type: str) -> str:
    if graph_type == "product-association":
        return "co_occurrence_count"
    if graph_type == "store-product":
        return "historical_units_sold"
    return "signal_weight"


@router.get("")
async def list_graphs(current_user: User = Depends(require_roles("retailer", "admin"))):
    """List available GraphX networks and their latest persisted summary metrics."""
    items = []
    for gtype in VALID_GRAPH_TYPES:
        df_sum = await _read_graph_df(gtype, "summary")
        if df_sum.empty:
            items.append({"graph_type": gtype, "available": False})
        else:
            rec = _records(df_sum.head(1))[0]
            rec["available"] = True
            items.append(rec)
    return {"graphs": items}


@router.get("/runs")
async def list_graph_runs(
    limit: int = Query(default=20, ge=1, le=50),
    current_user: User = Depends(require_roles("retailer", "admin")),
):
    """Return persisted GraphX run history from MinIO."""
    df = await asyncio.to_thread(read_all_parquet_in_prefix, GOLD_BUCKET, "graphx/runs/")
    if df.empty:
        return {"runs": [], "total": 0}
    df = df.sort_values("executed_at_utc", ascending=False)
    total = len(df)
    return {"runs": _records(df.head(limit)), "total": total}


@router.get("/{graph_type}/summary")
async def get_graph_summary(
    graph_type: str,
    run_id: str | None = None,
    current_user: User = Depends(require_roles("retailer", "admin")),
):
    """Return summary metrics, degree distribution, and top hub vertices for a graph."""
    df_sum = await _read_graph_df(graph_type, "summary", run_id)
    if df_sum.empty:
        raise HTTPException(status_code=404, detail=f"No persisted GraphX output for '{graph_type}'.")
    summary = _records(df_sum.head(1))[0]

    df_v = await _read_graph_df(graph_type, "vertices", run_id)
    degree_dist: dict[str, int] = {}
    top_hubs: list[dict[str, Any]] = []
    if not df_v.empty:
        bins = pd.cut(df_v["degree"], bins=[-1, 0, 1, 3, 10, 1000000], labels=["0", "1", "2-3", "4-10", "11+"])
        degree_dist = {str(k): int(v) for k, v in bins.value_counts().items()}
        hub_df = df_v[df_v["vertex_type"] != "session"] if "vertex_type" in df_v.columns else df_v
        top_hubs = _records(hub_df.sort_values("weighted_degree", ascending=False).head(8))

    return {"summary": summary, "degree_distribution": degree_dist, "top_hubs": top_hubs}


@router.get("/{graph_type}/vertices")
async def get_graph_vertices(
    graph_type: str,
    run_id: str | None = None,
    vertex_type: str | None = None,
    community_id: int | None = None,
    search: str | None = None,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(require_roles("retailer", "admin")),
):
    """Paginated, filterable vertex query over persisted GraphX outputs."""
    df = await _read_graph_df(graph_type, "vertices", run_id)
    if df.empty:
        return {"items": [], "total": 0, "limit": limit, "offset": offset}
    if vertex_type and "vertex_type" in df.columns:
        df = df[df["vertex_type"] == vertex_type]
    if community_id is not None and "community_id" in df.columns:
        df = df[df["community_id"] == community_id]
    if search:
        q = search.strip().lower()
        df = df[
            df["label"].astype(str).str.lower().str.contains(q, na=False)
            | df["entity_id"].astype(str).str.lower().str.contains(q, na=False)
        ]
    df = df.sort_values("weighted_degree", ascending=False)
    total = len(df)
    return {"items": _records(df.iloc[offset : offset + limit]), "total": total, "limit": limit, "offset": offset}


@router.get("/{graph_type}/edges")
async def get_graph_edges(
    graph_type: str,
    run_id: str | None = None,
    min_weight: float = Query(default=0.0, ge=0.0),
    search: str | None = None,
    stock_status: str | None = None,
    has_unmet_demand: bool | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(require_roles("retailer", "admin")),
):
    """Paginated, filterable edge query over persisted GraphX outputs."""
    df = await _read_graph_df(graph_type, "edges", run_id)
    if df.empty:
        return {"items": [], "total": 0, "limit": limit, "offset": offset}
    wcol = _edge_weight_col(graph_type)
    if wcol in df.columns and min_weight > 0:
        df = df[df[wcol] >= min_weight]
    if stock_status and "stock_status" in df.columns:
        df = df[df["stock_status"] == stock_status]
    if has_unmet_demand is not None and "has_unmet_demand" in df.columns:
        df = df[df["has_unmet_demand"] == has_unmet_demand]
    if search:
        q = search.strip().lower()
        df = df[
            df["src_label"].astype(str).str.lower().str.contains(q, na=False)
            | df["dst_label"].astype(str).str.lower().str.contains(q, na=False)
        ]
    if wcol in df.columns:
        df = df.sort_values(wcol, ascending=False)
    total = len(df)
    return {"items": _records(df.iloc[offset : offset + limit]), "total": total, "limit": limit, "offset": offset}


@router.get("/{graph_type}/communities")
async def get_graph_communities(
    graph_type: str,
    run_id: str | None = None,
    limit: int = Query(default=25, ge=1, le=50),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(require_roles("retailer", "admin")),
):
    """Return community summaries for a GraphX network."""
    df = await _read_graph_df(graph_type, "communities", run_id)
    if df.empty:
        return {"items": [], "total": 0, "limit": limit, "offset": offset}
    total = len(df)
    return {"items": _records(df.iloc[offset : offset + limit]), "total": total, "limit": limit, "offset": offset}


@router.get("/{graph_type}/vertices/{vertex_id}/neighbors")
async def get_vertex_neighbors(
    graph_type: str,
    vertex_id: str,
    run_id: str | None = None,
    limit: int = Query(default=50, ge=1, le=100),
    current_user: User = Depends(require_roles("retailer", "admin")),
):
    """Return the selected vertex and its bounded 1-hop neighborhood."""
    df_v = await _read_graph_df(graph_type, "vertices", run_id)
    if df_v.empty:
        raise HTTPException(status_code=404, detail="Graph vertices not found.")
    vid_str = str(vertex_id).strip()
    center_df = df_v[df_v["vertex_id"].astype(str) == vid_str]
    if center_df.empty:
        raise HTTPException(status_code=404, detail=f"Vertex {vertex_id} not found in '{graph_type}'.")

    df_e = await _read_graph_df(graph_type, "edges", run_id)
    if df_e.empty:
        return {"vertex": _records(center_df)[0], "neighbors": [], "edges": []}

    inc = df_e[(df_e["src_vertex_id"].astype(str) == vid_str) | (df_e["dst_vertex_id"].astype(str) == vid_str)]
    wcol = _edge_weight_col(graph_type)
    if wcol in inc.columns:
        inc = inc.sort_values(wcol, ascending=False)
    inc = inc.head(limit)

    neighbor_ids = set(inc["src_vertex_id"].astype(str).tolist() + inc["dst_vertex_id"].astype(str).tolist())
    neighbor_ids.discard(vid_str)
    neigh_df = df_v[df_v["vertex_id"].astype(str).isin(neighbor_ids)]
    return {
        "vertex": _records(center_df)[0],
        "neighbors": _records(neigh_df),
        "edges": _records(inc),
    }


@router.get("/{graph_type}/subgraph")
async def get_graph_subgraph(
    graph_type: str,
    run_id: str | None = None,
    community_id: int | None = None,
    vertex_type: str | None = None,
    min_weight: float = Query(default=0.0, ge=0.0),
    search: str | None = None,
    max_edges: int = Query(default=100, ge=1, le=150),
    current_user: User = Depends(require_roles("retailer", "admin")),
):
    """Return a bounded, sampled subgraph for interactive Cytoscape.js exploration."""
    df_v = await _read_graph_df(graph_type, "vertices", run_id)
    df_e = await _read_graph_df(graph_type, "edges", run_id)
    if df_v.empty:
        return {"nodes": [], "edges": [], "sampled": False, "total_vertices": 0, "total_edges": 0}

    total_v = len(df_v)
    total_e = len(df_e)

    v_filt = df_v.copy()
    if community_id is not None and "community_id" in v_filt.columns:
        v_filt = v_filt[v_filt["community_id"] == community_id]
    if vertex_type and "vertex_type" in v_filt.columns:
        v_filt = v_filt[v_filt["vertex_type"] == vertex_type]
    if search:
        q = search.strip().lower()
        v_filt = v_filt[
            v_filt["label"].astype(str).str.lower().str.contains(q, na=False)
            | v_filt["entity_id"].astype(str).str.lower().str.contains(q, na=False)
        ]

    e_filt = df_e.copy()
    wcol = _edge_weight_col(graph_type)
    if not e_filt.empty:
        if wcol in e_filt.columns and min_weight > 0:
            e_filt = e_filt[e_filt[wcol] >= min_weight]
        if (community_id is not None or vertex_type or search) and not v_filt.empty:
            allowed_vids = set(v_filt["vertex_id"].tolist())
            e_filt = e_filt[
                e_filt["src_vertex_id"].isin(allowed_vids) | e_filt["dst_vertex_id"].isin(allowed_vids)
            ]
        if wcol in e_filt.columns:
            e_filt = e_filt.sort_values(wcol, ascending=False)

    sampled = len(e_filt) > max_edges
    e_sub = e_filt.head(max_edges)

    if not e_sub.empty:
        incident_vids = set(e_sub["src_vertex_id"].tolist() + e_sub["dst_vertex_id"].tolist())
        # Include top isolated/filtered vertices up to 60 nodes if space remains
        extra_vids = set(v_filt.sort_values("weighted_degree", ascending=False).head(40)["vertex_id"].tolist())
        v_sub = df_v[df_v["vertex_id"].isin(incident_vids | extra_vids)]
    else:
        v_sub = v_filt.sort_values("weighted_degree", ascending=False).head(60)

    return {
        "nodes": _records(v_sub),
        "edges": _records(e_sub),
        "sampled": sampled or (len(v_sub) < total_v),
        "total_vertices": total_v,
        "total_edges": total_e,
    }
