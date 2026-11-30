"""Data Science & Decision Analytics API: ABC-XYZ Segmentation, Turnover, Lost Demand & Anomaly Detection."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_accessible_store_ids, require_roles
from app.models import CustomerEvent, Product, RestockRequest, Sale, Store, StoreProduct, User

router = APIRouter()


@router.get("/abc-xyz")
async def get_abc_xyz_segmentation(
    current_user: User = Depends(require_roles("retailer", "admin")),
    db: AsyncSession = Depends(get_db),
):
    """Compute real ABC (revenue Pareto) and XYZ (demand CV) segmentation from historical sales."""
    accessible = await get_accessible_store_ids(db, current_user)
    daily_stmt = (
        select(
            Product.id.label("product_id"),
            Product.name.label("name"),
            Product.category.label("category"),
            Sale.sale_date.label("sale_date"),
            func.sum(Sale.units_sold).label("units"),
            func.sum(Sale.revenue).label("rev"),
        )
        .join(Sale, Sale.product_id == Product.id)
    )
    if accessible is not None:
        daily_stmt = daily_stmt.where(Sale.store_id.in_(accessible))
    daily_cte = daily_stmt.group_by(Product.id, Product.name, Product.category, Sale.sale_date).cte("daily_sales")

    agg_stmt = (
        select(
            daily_cte.c.product_id,
            daily_cte.c.name,
            daily_cte.c.category,
            func.sum(daily_cte.c.rev).label("total_revenue"),
            func.sum(daily_cte.c.units).label("total_units"),
            func.avg(daily_cte.c.units).label("mean_daily"),
            func.coalesce(func.stddev_samp(daily_cte.c.units), 0.0).label("std_daily"),
        )
        .group_by(daily_cte.c.product_id, daily_cte.c.name, daily_cte.c.category)
        .order_by(func.sum(daily_cte.c.rev).desc())
    )
    rows = (await db.execute(agg_stmt)).all()
    if not rows:
        return {"items": [], "matrix_counts": {}}

    total_rev = max(1e-6, sum(float(r.total_revenue or 0) for r in rows))
    cum_rev = 0.0
    matrix: dict[str, int] = {}
    items = []
    for r in rows:
        rev = float(r.total_revenue or 0)
        units = int(r.total_units or 0)
        mean_d = float(r.mean_daily or 0)
        std_d = float(r.std_daily or 0)
        cv = std_d / (mean_d + 1e-6)
        cum_rev += rev
        cum_share = cum_rev / total_rev
        abc = "A" if cum_share <= 0.70 else ("B" if cum_share <= 0.90 else "C")
        xyz = "X" if cv <= 0.5 else ("Y" if cv <= 1.0 else "Z")
        seg = abc + xyz
        matrix[seg] = matrix.get(seg, 0) + 1
        items.append(
            {
                "product_id": str(r.product_id),
                "name": r.name,
                "category": r.category,
                "total_revenue": round(rev, 2),
                "total_units": units,
                "cv": round(cv, 3),
                "abc_class": abc,
                "xyz_class": xyz,
                "segment": seg,
            }
        )

    return {
        "total_revenue": round(total_rev, 2),
        "matrix_counts": matrix,
        "items": items,
    }


@router.get("/inventory-health")
async def get_inventory_health_and_lost_demand(
    current_user: User = Depends(require_roles("retailer", "admin")),
    db: AsyncSession = Depends(get_db),
):
    """Store benchmarking, inventory turnover proxy, slow-movers, and lost-demand estimates."""
    accessible = await get_accessible_store_ids(db, current_user)
    sp_stmt = (
        select(Store.id, Store.name, Product.id, Product.name, Product.unit_price, StoreProduct.current_stock, StoreProduct.reorder_point)
        .join(StoreProduct, StoreProduct.store_id == Store.id)
        .join(Product, StoreProduct.product_id == Product.id)
    )
    sales_stmt = select(Sale.store_id, Sale.product_id, func.sum(Sale.units_sold), func.sum(Sale.revenue)).group_by(Sale.store_id, Sale.product_id)
    oos_stmt = select(CustomerEvent.store_id, CustomerEvent.product_id, func.count(CustomerEvent.id)).where(CustomerEvent.event_type == "oos_search").group_by(CustomerEvent.store_id, CustomerEvent.product_id)
    rr_stmt = select(RestockRequest.store_id, RestockRequest.product_id, func.count(RestockRequest.id)).group_by(RestockRequest.store_id, RestockRequest.product_id)
    if accessible is not None:
        sp_stmt = sp_stmt.where(Store.id.in_(accessible))
        sales_stmt = sales_stmt.where(Sale.store_id.in_(accessible))
        oos_stmt = oos_stmt.where(CustomerEvent.store_id.in_(accessible))
        rr_stmt = rr_stmt.where(RestockRequest.store_id.in_(accessible))

    sp_rows = (await db.execute(sp_stmt)).all()
    sales_rows = (await db.execute(sales_stmt)).all()
    sales_map = {(r[0], r[1]): (int(r[2]), float(r[3])) for r in sales_rows}

    oos_rows = (await db.execute(oos_stmt)).all()
    oos_map = {(r[0], r[1]): int(r[2]) for r in oos_rows}

    rr_rows = (await db.execute(rr_stmt)).all()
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
    accessible = await get_accessible_store_ids(db, current_user)
    stale_cutoff = datetime.now(timezone.utc) - timedelta(hours=48)
    sp_stmt = (
        select(StoreProduct, Store, Product)
        .join(Store, StoreProduct.store_id == Store.id)
        .join(Product, StoreProduct.product_id == Product.id)
    )
    oos_stmt = (
        select(CustomerEvent.store_id, CustomerEvent.product_id, func.count(CustomerEvent.id))
        .where(CustomerEvent.event_type == "oos_search")
        .group_by(CustomerEvent.store_id, CustomerEvent.product_id)
    )
    if accessible is not None:
        sp_stmt = sp_stmt.where(Store.id.in_(accessible))
        oos_stmt = oos_stmt.where(CustomerEvent.store_id.in_(accessible))
    rows = (await db.execute(sp_stmt)).all()
    oos_rows = (await db.execute(oos_stmt)).all()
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


@router.get("/eda-summary")
async def get_eda_summary(
    current_user: User = Depends(require_roles("retailer", "admin")),
    db: AsyncSession = Depends(get_db),
):
    """Real SQL EDA summary separating observed sales from customer intent signals."""
    from app.models.platform_v3 import PickupRequest

    accessible = await get_accessible_store_ids(db, current_user)
    sale_f = [Sale.store_id.in_(accessible)] if accessible is not None else []
    ev_f = [CustomerEvent.store_id.in_(accessible)] if accessible is not None else []
    rr_f = [RestockRequest.store_id.in_(accessible)] if accessible is not None else []
    pk_f = [PickupRequest.store_id.in_(accessible)] if accessible is not None else []

    total_sales_rows = (await db.execute(select(func.count(Sale.id)).where(*sale_f))).scalar_one()
    zero_sales_rows = (await db.execute(select(func.count(Sale.id)).where(*sale_f, Sale.units_sold == 0))).scalar_one()
    total_units = float((await db.execute(select(func.coalesce(func.sum(Sale.units_sold), 0)).where(*sale_f))).scalar_one())

    ev_counts_rows = (
        await db.execute(select(CustomerEvent.event_type, func.count(CustomerEvent.id)).where(*ev_f).group_by(CustomerEvent.event_type))
    ).all()
    ev_counts = {str(k): int(v) for k, v in ev_counts_rows}
    restock_reqs = (await db.execute(select(func.count(RestockRequest.id)).where(*rr_f))).scalar_one()
    total_pickups = (await db.execute(select(func.count(PickupRequest.id)).where(*pk_f))).scalar_one()
    collected_pickups = (
        await db.execute(select(func.count(PickupRequest.id)).where(*pk_f, PickupRequest.status == "collected"))
    ).scalar_one()

    return {
        "observed_sales": {
            "total_rows": int(total_sales_rows),
            "zero_sales_rows": int(zero_sales_rows),
            "intermittency_pct": round((zero_sales_rows / max(1, total_sales_rows)) * 100.0, 2),
            "total_units_sold": total_units,
        },
        "customer_intent_signals": {
            "views": ev_counts.get("view", 0),
            "searches": ev_counts.get("search", 0),
            "oos_searches": ev_counts.get("oos_search", 0),
            "restock_requests": int(restock_reqs),
            "pickup_submissions": int(total_pickups),
            "collected_pickups": int(collected_pickups),
        },
        "data_note": "[SYNTHETIC] Operational dataset summary; Kaggle M5 benchmark is evaluated separately (is_synthetic=False).",
    }


@router.get("/discount-outcomes")
async def get_discount_outcomes(
    current_user: User = Depends(require_roles("retailer", "admin")),
    db: AsyncSession = Depends(get_db),
):
    """Observational summary of approved/rejected discount recommendations (not a causal uplift claim)."""
    from app.models.platform_v3 import DiscountRecommendation

    accessible = await get_accessible_store_ids(db, current_user)
    stmt = (
        select(DiscountRecommendation, Product)
        .join(Product, DiscountRecommendation.product_id == Product.id)
    )
    if accessible is not None:
        stmt = stmt.where(DiscountRecommendation.store_id.in_(accessible))
    rows = (
        await db.execute(stmt.order_by(DiscountRecommendation.created_at.desc()).limit(30))
    ).all()
    return {
        "methodology_note": "Observational tracking of discount decisions; causal sales uplift requires randomized price experiments.",
        "items": [
            {
                "id": str(d.id),
                "product_name": p.name,
                "status": d.status,
                "is_published": d.is_published,
                "recommended_discount_pct": d.recommended_discount_pct,
                "expected_revenue": d.expected_revenue,
                "expected_margin_pct": d.expected_margin_pct,
            }
            for d, p in rows
        ],
    }
