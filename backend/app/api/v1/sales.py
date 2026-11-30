"""Observed Sales endpoints."""
import uuid
from datetime import date, timedelta
from decimal import Decimal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import require_roles, require_store_access
from app.models import Sale, StoreProduct, User
from app.models.platform_v3 import StockMovement
from app.schemas.sales import SaleCreate, SaleResponse
from app.streaming.outbox import enqueue_outbox_event, try_flush_outbox_background
from app.streaming.pipeline import SALES_TOPIC

router = APIRouter()


@router.get("/{store_id}", response_model=list[SaleResponse])
async def get_store_sales(
    store_id: uuid.UUID,
    product_id: uuid.UUID | None = None,
    days: int = Query(default=60, ge=1, le=365),
    limit: int = Query(default=200, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("retailer", "staff", "admin")),
):
    await require_store_access(db, current_user, store_id)
    cutoff = date.today() - timedelta(days=days)
    stmt = select(Sale).where(Sale.store_id == store_id, Sale.sale_date >= cutoff)
    if product_id:
        stmt = stmt.where(Sale.product_id == product_id)
    stmt = stmt.order_by(Sale.sale_date.asc()).offset(offset).limit(limit)
    rows = (await db.execute(stmt)).scalars().all()
    return [SaleResponse.model_validate(r) for r in rows]


@router.post("", response_model=SaleResponse, status_code=status.HTTP_201_CREATED)
async def record_sale(
    payload: SaleCreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("retailer", "staff", "admin")),
):
    await require_store_access(db, current_user, payload.store_id, permission="inventory")
    sp = (
        await db.execute(
            select(StoreProduct)
            .where(
                StoreProduct.store_id == payload.store_id,
                StoreProduct.product_id == payload.product_id,
            )
            .with_for_update()
        )
    ).scalar_one_or_none()
    if not sp:
        raise HTTPException(status_code=404, detail="Store-product record not found")
    sellable = sp.current_stock - sp.reserved_stock
    if sellable < payload.units_sold:
        raise HTTPException(
            status_code=409,
            detail=f"Insufficient sellable stock ({sellable} available, {sp.reserved_stock} reserved)",
        )

    sp.current_stock -= payload.units_sold
    revenue = (Decimal(payload.units_sold) * payload.price).quantize(Decimal("0.01"))
    sale = Sale(
        store_id=payload.store_id,
        product_id=payload.product_id,
        sale_date=payload.sale_date,
        units_sold=payload.units_sold,
        price=payload.price,
        revenue=revenue,
        is_promo=payload.is_promo,
        is_synthetic=False,
    )
    db.add(sale)
    db.add(
        StockMovement(
            store_id=payload.store_id,
            product_id=payload.product_id,
            movement_type="sale",
            quantity_delta=-payload.units_sold,
            reason=f"POS sale recorded on {payload.sale_date.isoformat()}",
            created_by=current_user.username,
        )
    )
    await db.flush()

    enqueue_outbox_event(
        db,
        topic=SALES_TOPIC,
        artifact_id="sales-event-v1",
        event_type="sale.recorded",
        aggregate_type="sale",
        aggregate_id=str(sale.id),
        store_id=payload.store_id,
        product_id=payload.product_id,
        payload={
            "sale_date": payload.sale_date.isoformat(),
            "units_sold": payload.units_sold,
            "price": float(payload.price),
            "revenue": float(revenue),
            "is_promo": payload.is_promo,
            "is_synthetic": False,
        },
    )
    await db.commit()
    await db.refresh(sale)
    background_tasks.add_task(try_flush_outbox_background)
    return SaleResponse.model_validate(sale)
