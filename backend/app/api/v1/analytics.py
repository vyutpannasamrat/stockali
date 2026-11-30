"""Retail Intelligence Dashboard, Stockouts, Replenishment & Admin Analytics."""
import uuid
from datetime import date, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_accessible_store_ids, require_roles, require_store_access
from app.models import (
    CustomerEvent,
    Forecast,
    ModelExperiment,
    Product,
    ReplenishmentRecommendation,
    RestockRequest,
    Sale,
    Store,
    StoreProduct,
    User,
)
from app.schemas.forecast import RESEARCH_DISCLAIMER, ReplenishmentResponse

router = APIRouter()


@router.get("/dashboard")
async def get_dashboard_summary(
    store_id: uuid.UUID | None = None,
    category: str | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("retailer", "staff", "admin")),
):
    """Real database-backed KPIs for the Retailer Dashboard."""
    accessible = await get_accessible_store_ids(db, current_user)
    if store_id:
        await require_store_access(db, current_user, store_id)

    sp_filter = []
    sale_filter_7d = [Sale.sale_date >= date.today() - timedelta(days=7)]
    sale_filter_1d = [Sale.sale_date >= date.today() - timedelta(days=2)]
    if accessible is not None:
        sp_filter.append(StoreProduct.store_id.in_(accessible))
        sale_filter_7d.append(Sale.store_id.in_(accessible))
        sale_filter_1d.append(Sale.store_id.in_(accessible))
    if store_id:
        sp_filter.append(StoreProduct.store_id == store_id)
        sale_filter_7d.append(Sale.store_id == store_id)
        sale_filter_1d.append(Sale.store_id == store_id)
    if category:
        cat_pids = select(Product.id).where(Product.category == category)
        sp_filter.append(StoreProduct.product_id.in_(cat_pids))
        sale_filter_7d.append(Sale.product_id.in_(cat_pids))
        sale_filter_1d.append(Sale.product_id.in_(cat_pids))

    total_products = (await db.execute(select(func.count(Product.id)))).scalar_one()
    total_stores = (await db.execute(select(func.count(Store.id)))).scalar_one()

    inv_val_q = (
        select(func.coalesce(func.sum(StoreProduct.current_stock * Product.unit_cost), 0))
        .join(Product, StoreProduct.product_id == Product.id)
        .where(*sp_filter)
    )
    inventory_value = float((await db.execute(inv_val_q)).scalar_one())

    low_stock_count = (
        await db.execute(
            select(func.count(StoreProduct.id)).where(
                *sp_filter,
                StoreProduct.current_stock > 0,
                StoreProduct.current_stock <= StoreProduct.reorder_point,
            )
        )
    ).scalar_one()

    stockout_count = (
        await db.execute(
            select(func.count(StoreProduct.id)).where(
                *sp_filter, StoreProduct.current_stock == 0
            )
        )
    ).scalar_one()

    weekly_sales_units = int(
        (
            await db.execute(
                select(func.coalesce(func.sum(Sale.units_sold), 0)).where(*sale_filter_7d)
            )
        ).scalar_one()
    )
    weekly_revenue = float(
        (
            await db.execute(
                select(func.coalesce(func.sum(Sale.revenue), 0)).where(*sale_filter_7d)
            )
        ).scalar_one()
    )
    daily_sales_units = int(
        (
            await db.execute(
                select(func.coalesce(func.sum(Sale.units_sold), 0)).where(*sale_filter_1d)
            )
        ).scalar_one()
    )

    ev_filter = [
        CustomerEvent.event_date >= date.today() - timedelta(days=7),
        CustomerEvent.is_bot_suspected.is_(False),
        CustomerEvent.event_type.in_(["oos_search", "notify_me", "unavailable_pickup"]),
    ]
    if accessible is not None:
        ev_filter.append(CustomerEvent.store_id.in_(accessible))
    if store_id:
        ev_filter.append(CustomerEvent.store_id == store_id)
    unmet_demand_signals_7d = (
        await db.execute(select(func.count(CustomerEvent.id)).where(*ev_filter))
    ).scalar_one()

    forecast_filter = [Forecast.model_tier == "F2", Forecast.model_name == "lgbm"]
    if accessible is not None:
        forecast_filter.append(Forecast.store_id.in_(accessible))
    if store_id:
        forecast_filter.append(Forecast.store_id == store_id)
    forecast_7d_units = float(
        (
            await db.execute(
                select(func.coalesce(func.sum(Forecast.predicted_units), 0)).where(*forecast_filter)
            )
        ).scalar_one()
    )

    # Daily observed sales trend (last 30 days)
    trend_filter = [Sale.sale_date >= date.today() - timedelta(days=30)]
    if accessible is not None:
        trend_filter.append(Sale.store_id.in_(accessible))
    if store_id:
        trend_filter.append(Sale.store_id == store_id)
    trend_rows = (
        await db.execute(
            select(Sale.sale_date, func.sum(Sale.units_sold), func.sum(Sale.revenue))
            .where(*trend_filter)
            .group_by(Sale.sale_date)
            .order_by(Sale.sale_date.asc())
        )
    ).all()

    return {
        "kpis": {
            "total_products": total_products,
            "total_stores": total_stores,
            "inventory_value": round(inventory_value, 2),
            "daily_sales_units": daily_sales_units,
            "weekly_sales_units": weekly_sales_units,
            "weekly_revenue": round(weekly_revenue, 2),
            "low_stock_products": low_stock_count,
            "stockout_products": stockout_count,
            "unmet_demand_signals_7d": unmet_demand_signals_7d,
            "forecasted_demand_7d": round(forecast_7d_units, 1),
        },
        "sales_trend_30d": [
            {
                "date": d.isoformat(),
                "observed_sales": int(u),
                "revenue": float(r),
            }
            for d, u, r in trend_rows
        ],
        "data_note": "[SYNTHETIC] Observed sales and estimated demand are tracked separately.",
        "disclaimer": RESEARCH_DISCLAIMER,
    }


@router.get("/stockouts")
async def get_stockout_alerts(
    store_id: uuid.UUID | None = None,
    limit: int = Query(default=30, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("retailer", "staff", "admin")),
):
    accessible = await get_accessible_store_ids(db, current_user)
    if store_id:
        await require_store_access(db, current_user, store_id)
    stmt = (
        select(StoreProduct, Store, Product)
        .join(Store, StoreProduct.store_id == Store.id)
        .join(Product, StoreProduct.product_id == Product.id)
        .where(StoreProduct.current_stock <= StoreProduct.reorder_point)
    )
    if accessible is not None:
        stmt = stmt.where(StoreProduct.store_id.in_(accessible))
    if store_id:
        stmt = stmt.where(StoreProduct.store_id == store_id)
    stmt = stmt.order_by(StoreProduct.current_stock.asc()).limit(limit)

    rows = (await db.execute(stmt)).all()
    alerts = []
    for sp, st, pr in rows:
        risk = (
            "critical"
            if sp.current_stock == 0
            else ("high" if sp.current_stock <= sp.reorder_point // 2 else "medium")
        )
        alerts.append(
            {
                "store_id": str(st.id),
                "product_id": str(pr.id),
                "store_name": st.name,
                "product_name": pr.name,
                "sku": pr.sku,
                "category": pr.category,
                "current_stock": sp.current_stock,
                "reorder_point": sp.reorder_point,
                "pending_orders": sp.pending_orders,
                "risk_level": risk,
                "data_note": "[SYNTHETIC]",
            }
        )
    return alerts


@router.get("/replenishment", response_model=list[ReplenishmentResponse])
async def get_replenishment_recommendations(
    store_id: uuid.UUID | None = None,
    only_reorder: bool = False,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("retailer", "staff", "admin")),
):
    accessible = await get_accessible_store_ids(db, current_user)
    if store_id:
        await require_store_access(db, current_user, store_id)
    stmt = (
        select(ReplenishmentRecommendation, Store, Product)
        .join(Store, ReplenishmentRecommendation.store_id == Store.id)
        .join(Product, ReplenishmentRecommendation.product_id == Product.id)
    )
    if accessible is not None:
        stmt = stmt.where(ReplenishmentRecommendation.store_id.in_(accessible))
    if store_id:
        stmt = stmt.where(ReplenishmentRecommendation.store_id == store_id)
    if only_reorder:
        stmt = stmt.where(ReplenishmentRecommendation.suggested_reorder_qty > 0)
    stmt = stmt.order_by(ReplenishmentRecommendation.suggested_reorder_qty.desc()).limit(150)

    rows = (await db.execute(stmt)).all()
    out = []
    for rec, st, pr in rows:
        r = ReplenishmentResponse.model_validate(rec)
        r.store_name = st.name
        r.product_name = pr.name
        out.append(r)
    return out


@router.get("/admin/overview")
async def get_admin_overview(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    """Platform-wide statistics & data quality audit for Administrators."""
    users_by_role_rows = (
        await db.execute(select(User.role, func.count(User.id)).group_by(User.role))
    ).all()
    stores_count = (await db.execute(select(func.count(Store.id)))).scalar_one()
    products_count = (await db.execute(select(func.count(Product.id)))).scalar_one()
    sales_count = (await db.execute(select(func.count(Sale.id)))).scalar_one()
    events_count = (await db.execute(select(func.count(CustomerEvent.id)))).scalar_one()
    bot_events_count = (
        await db.execute(
            select(func.count(CustomerEvent.id)).where(CustomerEvent.is_bot_suspected.is_(True))
        )
    ).scalar_one()
    forecasts_count = (await db.execute(select(func.count(Forecast.id)))).scalar_one()
    experiments_count = (await db.execute(select(func.count(ModelExperiment.id)))).scalar_one()
    open_restock_count = (
        await db.execute(
            select(func.count(RestockRequest.id)).where(RestockRequest.status == "open")
        )
    ).scalar_one()

    return {
        "users_by_role": {r: int(c) for r, c in users_by_role_rows},
        "counts": {
            "stores": stores_count,
            "products": products_count,
            "sales_rows": sales_count,
            "customer_events": events_count,
            "bot_flagged_events": bot_events_count,
            "forecasts": forecasts_count,
            "model_experiments": experiments_count,
            "open_restock_requests": open_restock_count,
        },
        "data_quality": {
            "all_synthetic_mode": True,
            "bot_filter_rate_pct": round(
                (bot_events_count / events_count * 100.0) if events_count else 0.0, 2
            ),
        },
        "data_note": "[SYNTHETIC] Platform data quality & audit metrics.",
    }
