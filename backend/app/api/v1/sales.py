"""Observed Sales endpoints."""
import uuid
from datetime import date, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import require_roles
from app.models import Sale, StoreProduct, User
from app.schemas.sales import SaleCreate, SaleResponse

router = APIRouter()


@router.get("/{store_id}", response_model=list[SaleResponse])
async def get_store_sales(
    store_id: uuid.UUID,
    product_id: uuid.UUID | None = None,
    days: int = Query(default=60, ge=1, le=365),
    db: AsyncSession = Depends(get_db),
):
    cutoff = date.today() - timedelta(days=days)
    stmt = select(Sale).where(Sale.store_id == store_id, Sale.sale_date >= cutoff)
    if product_id:
        stmt = stmt.where(Sale.product_id == product_id)
    stmt = stmt.order_by(Sale.sale_date.asc())
    rows = (await db.execute(stmt)).scalars().all()
    return [SaleResponse.model_validate(r) for r in rows]


@router.post("", response_model=SaleResponse, status_code=status.HTTP_201_CREATED)
async def record_sale(
    payload: SaleCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("retailer", "admin")),
):
    sp = (
        await db.execute(
            select(StoreProduct).where(
                StoreProduct.store_id == payload.store_id,
                StoreProduct.product_id == payload.product_id,
            )
        )
    ).scalar_one_or_none()
    if not sp:
        raise HTTPException(status_code=404, detail="Store-product record not found")
    if sp.current_stock < payload.units_sold:
        raise HTTPException(
            status_code=400,
            detail=f"Insufficient stock ({sp.current_stock} available)",
        )

    sp.current_stock -= payload.units_sold
    sale = Sale(
        store_id=payload.store_id,
        product_id=payload.product_id,
        sale_date=payload.sale_date,
        units_sold=payload.units_sold,
        price=payload.price,
        revenue=(Decimal(payload.units_sold) * payload.price).quantize(Decimal("0.01")),
        is_promo=payload.is_promo,
        is_synthetic=True,
    )
    db.add(sale)
    await db.commit()
    await db.refresh(sale)
    return SaleResponse.model_validate(sale)
