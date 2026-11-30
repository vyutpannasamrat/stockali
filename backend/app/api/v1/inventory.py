"""Inventory Management endpoints."""
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import require_roles, require_store_access
from app.models import InventorySnapshot, Product, Store, StoreProduct, User
from app.schemas.inventory import (
    InventorySnapshotResponse,
    StoreProductResponse,
    StoreProductUpdate,
)
from app.streaming.outbox import enqueue_outbox_event, try_flush_outbox_background
from app.streaming.pipeline import INVENTORY_TOPIC

router = APIRouter()


def _stock_status(current: int, reorder_pt: int) -> str:
    if current == 0:
        return "out_of_stock"
    if current <= reorder_pt:
        return "low_stock"
    return "in_stock"


@router.get("/{store_id}", response_model=list[StoreProductResponse])
async def get_store_inventory(
    store_id: uuid.UUID,
    status_filter: str | None = Query(default=None, pattern="^(in_stock|low_stock|out_of_stock)$"),
    q: str | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("retailer", "staff", "admin")),
):
    await require_store_access(db, current_user, store_id, permission="inventory")
    stmt = (
        select(StoreProduct, Product, Store)
        .join(Product, StoreProduct.product_id == Product.id)
        .join(Store, StoreProduct.store_id == Store.id)
        .where(StoreProduct.store_id == store_id)
    )
    if q:
        stmt = stmt.where(Product.name.ilike(f"%{q}%") | Product.sku.ilike(f"%{q}%"))
    stmt = stmt.order_by(StoreProduct.current_stock.asc(), Product.name)

    rows = (await db.execute(stmt)).all()
    results: list[StoreProductResponse] = []
    for sp, prod, store in rows:
        st_status = _stock_status(sp.current_stock, sp.reorder_point)
        if status_filter and st_status != status_filter:
            continue
        item = StoreProductResponse.model_validate(sp)
        item.store_name = store.name
        item.product_name = prod.name
        item.sku = prod.sku
        item.category = prod.category
        item.unit_price = prod.unit_price
        item.stock_status = st_status
        results.append(item)
    return results


@router.put("/{store_id}/{product_id}", response_model=StoreProductResponse)
async def update_store_inventory(
    store_id: uuid.UUID,
    product_id: uuid.UUID,
    payload: StoreProductUpdate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("retailer", "staff", "admin")),
):
    await require_store_access(db, current_user, store_id, permission="inventory")
    stmt = (
        select(StoreProduct, Product, Store)
        .join(Product, StoreProduct.product_id == Product.id)
        .join(Store, StoreProduct.store_id == Store.id)
        .where(StoreProduct.store_id == store_id, StoreProduct.product_id == product_id)
        .with_for_update()
    )
    row = (await db.execute(stmt)).first()
    if not row:
        raise HTTPException(status_code=404, detail="Store-product inventory record not found")

    sp, prod, store = row
    if payload.current_stock < sp.reserved_stock:
        raise HTTPException(
            status_code=409,
            detail=f"Cannot set stock to {payload.current_stock} below reserved pickup stock ({sp.reserved_stock})",
        )
    prev_stock = sp.current_stock
    sp.current_stock = payload.current_stock
    if payload.reorder_point is not None:
        sp.reorder_point = payload.reorder_point
    if payload.lead_time_days is not None:
        sp.lead_time_days = payload.lead_time_days
    if payload.pending_orders is not None:
        sp.pending_orders = payload.pending_orders

    enqueue_outbox_event(
        db,
        topic=INVENTORY_TOPIC,
        artifact_id="inventory-event-v1",
        event_type="inventory.updated",
        aggregate_type="store_product",
        aggregate_id=str(sp.id),
        store_id=store_id,
        product_id=product_id,
        payload={
            "previous_stock": prev_stock,
            "new_stock": sp.current_stock,
            "quantity_delta": sp.current_stock - prev_stock,
            "reorder_point": sp.reorder_point,
            "pending_orders": sp.pending_orders,
            "is_synthetic": True,
        },
    )
    await db.commit()
    await db.refresh(sp)
    background_tasks.add_task(try_flush_outbox_background)

    resp = StoreProductResponse.model_validate(sp)
    resp.store_name = store.name
    resp.product_name = prod.name
    resp.sku = prod.sku
    resp.category = prod.category
    resp.unit_price = prod.unit_price
    resp.stock_status = _stock_status(sp.current_stock, sp.reorder_point)
    return resp


@router.get("/{store_id}/snapshots", response_model=list[InventorySnapshotResponse])
async def get_inventory_snapshots(
    store_id: uuid.UUID,
    product_id: uuid.UUID | None = None,
    days: int = Query(default=30, ge=1, le=365),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("retailer", "staff", "admin")),
):
    await require_store_access(db, current_user, store_id, permission="inventory")
    stmt = select(InventorySnapshot).where(InventorySnapshot.store_id == store_id)
    if product_id:
        stmt = stmt.where(InventorySnapshot.product_id == product_id)
    stmt = stmt.order_by(InventorySnapshot.snapshot_date.desc()).limit(days * 25)
    rows = (await db.execute(stmt)).scalars().all()
    return [InventorySnapshotResponse.model_validate(r) for r in rows]
