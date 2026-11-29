"""Data Science & Decision Analytics API: ABC-XYZ Segmentation, Turnover, Lost Demand & Anomaly Detection."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import require_roles
from app.models import CustomerEvent, Product, RestockRequest, Sale, Store, StoreProduct, User

router = APIRouter()


@router.get("/abc-xyz")
async def get_abc_xyz_segmentation(
    current_user: User = Depends(require_roles("retailer", "admin")),
    db: AsyncSession = Depends(get_db),
):
    """Compute real ABC (revenue Pareto) and XYZ (demand CV) segmentation from historical sales."""
    rows = (
        await db.execute(
            select(
                Product.id,
                Product.name,
                Product.category,
                Sale.sale_date,
                func.sum(Sale.units_sold).label("units"),
                func.sum(Sale.revenue).label("rev"),
            )
            .join(Sale, Sale.product_id == Product.id)
            .group_by(Product.id, Product.name, Product.category, Sale.sale_date)
        )
    ).all()
    if not rows:
        return {"items": [], "matrix_counts": {}}

    df = pd.DataFrame(rows, columns=["product_id", "name", "category", "sale_date", "units", "rev"])
    df["units"] = df["units"].astype(float)
    df["rev"] = df["rev"].astype(float)

    agg = df.groupby(["product_id", "name", "category"], as_index=False).agg(
        total_revenue=("rev", "sum"),
        total_units=("units", "sum"),
        mean_daily=("units", "mean"),
        std_daily=("units", "std"),
    )
    agg["std_daily"] = agg["std_daily"].fillna(0.0)
    agg["cv"] = agg["std_daily"] / (agg["mean_daily"] + 1e-6)
    agg = agg.sort_values("total_revenue", ascending=False).reset_index(drop=True)

    total_rev = max(1e-6, float(agg["total_revenue"].sum()))
    agg["cum_share"] = agg["total_revenue"].cumsum() / total_rev
    agg["abc_class"] = np.where(agg["cum_share"] <= 0.70, "A", np.where(agg["cum_share"] <= 0.90, "B", "C"))
    agg["xyz_class"] = np.where(agg["cv"] <= 0.5, "X", np.where(agg["cv"] <= 1.0, "Y", "Z"))
    agg["segment"] = agg["abc_class"] + agg["xyz_class"]

    matrix = agg["segment"].value_counts().to_dict()
    return {
        "total_revenue": round(total_rev, 2),
        "matrix_counts": {k: int(v) for k, v in matrix.items()},
        "items": [
            {
                "product_id": str(r["product_id"]),
                "name": r["name"],
                "category": r["category"],
                "total_revenue": round(float(r["total_revenue"]), 2),
                "total_units": int(r["total_units"]),
                "cv": round(float(r["cv"]), 3),
                "abc_class": r["abc_class"],
                "xyz_class": r["xyz_class"],
                "segment": r["segment"],
            }
            for _, r in agg.iterrows()
        ],
    }


@router.get("/inventory-health")
async def get_inventory_health_and_lost_demand(
    current_user: User = Depends(require_roles("retailer", "admin")),
    db: AsyncSession = Depends(get_db),
):
    """Store benchmarking, inventory turnover proxy, slow-movers, and lost-demand estimates."""
    sp_rows = (
        await db.execute(
            select(Store.id, Store.name, Product.id, Product.name, Product.unit_price, StoreProduct.current_stock, StoreProduct.reorder_point)
            .join(StoreProduct, StoreProduct.store_id == Store.id)
            .join(Product, StoreProduct.product_id == Product.id)
        )
    ).all()
    sales_rows = (
        await db.execute(
            select(Sale.store_id, Sale.product_id, func.sum(Sale.units_sold), func.sum(Sale.revenue))
            .group_by(Sale.store_id, Sale.product_id)
        )
    ).all()
    sales_map = {(r[0], r[1]): (int(r[2]), float(r[3])) for r in sales_rows}

    oos_rows = (
        await db.execute(
            select(CustomerEvent.store_id, CustomerEvent.product_id, func.count(CustomerEvent.id))
            .where(CustomerEvent.event_type == "oos_search")
            .group_by(CustomerEvent.store_id, CustomerEvent.product_id)
        )
    ).all()
    oos_map = {(r[0], r[1]): int(r[2]) for r in oos_rows}

    rr_rows = (
        await db.execute(
            select(RestockRequest.store_id, RestockRequest.product_id, func.count(RestockRequest.id))
            .group_by(RestockRequest.store_id, RestockRequest.product_id)
        )
    ).all()
    rr_map = {(r[0], r[1]): int(r[2]) for r in rr_rows}

    store_bench: dict[str, dict] = {}
    slow_movers = []
    for sid, sname, pid, pname, uprice, stock, rop in sp_rows:
        units, rev = sales_map.get((sid, pid), (0, 0.0))
        oos_cnt = oos_map.get((sid, pid), 0)
        rr_cnt = rr_map.get((sid, pid), 0)
        est_unmet_units = oos_cnt + rr_cnt * 2
        est_lost_rev = round(est_unmet_units * float(uprice), 2)
        sb = store_bench.setdefault(
            str(sid),
            {"store_id": str(sid), "store_name": sname, "observed_revenue": 0.0, "total_stock": 0, "oos_listings": 0, "est_lost_revenue": 0.0},
        )
        sb["observed_revenue"] = round(sb["observed_revenue"] + rev, 2)
        sb["total_stock"] += stock
        if stock == 0:
            sb["oos_listings"] += 1
        sb["est_lost_revenue"] = round(sb["est_lost_revenue"] + est_lost_rev, 2)

        turnover = round(units / max(1, stock), 2)
        if stock > rop * 3 and turnover < 5.0:
            slow_movers.append(
                {
                    "store_name": sname,
                    "product_name": pname,
                    "current_stock": stock,
                    "historical_units": units,
                    "turnover_ratio": turnover,
                }
            )

    return {
        "store_benchmarks": list(store_bench.values()),
        "slow_moving_items": slow_movers[:15],
        "note": "Estimated lost demand is derived from observed oos_search + restock_request counts and labeled separately from observed sales.",
    }


@router.get("/anomalies")
async def detect_inventory_anomalies(
    current_user: User = Depends(require_roles("retailer", "admin")),
    db: AsyncSession = Depends(get_db),
):
    """Detect zero-stock high-demand mismatches and stale inventory anomalies."""
    stale_cutoff = datetime.now(timezone.utc) - timedelta(hours=48)
    rows = (
        await db.execute(
            select(StoreProduct, Store, Product)
            .join(Store, StoreProduct.store_id == Store.id)
            .join(Product, StoreProduct.product_id == Product.id)
        )
    ).all()
    oos_rows = (
        await db.execute(
            select(CustomerEvent.store_id, CustomerEvent.product_id, func.count(CustomerEvent.id))
            .where(CustomerEvent.event_type == "oos_search")
            .group_by(CustomerEvent.store_id, CustomerEvent.product_id)
        )
    ).all()
    oos_map = {(r[0], r[1]): int(r[2]) for r in oos_rows}

    anomalies = []
    for sp, st, p in rows:
        oos_cnt = oos_map.get((st.id, p.id), 0)
        if sp.current_stock == 0 and oos_cnt >= 5:
            anomalies.append(
                {
                    "severity": "high",
                    "type": "stockout_with_high_search_demand",
                    "store_name": st.name,
                    "product_name": p.name,
                    "detail": f"Stock is 0 while {oos_cnt} OOS searches were recorded.",
                }
            )
        elif sp.updated_at and sp.updated_at < stale_cutoff:
            anomalies.append(
                {
                    "severity": "medium",
                    "type": "stale_inventory_timestamp",
                    "store_name": st.name,
                    "product_name": p.name,
                    "detail": f"Last updated {sp.updated_at.isoformat()} (>48h ago).",
                }
            )
    return {"anomaly_count": len(anomalies), "anomalies": anomalies[:25]}
