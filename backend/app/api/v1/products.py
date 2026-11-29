"""Product Catalog & Availability Discovery endpoints."""
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from geoalchemy2.functions import ST_DWithin, ST_Distance, ST_GeogFromText
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import require_roles
from app.models import Product, Store, StoreProduct, User
from app.schemas.product import ProductCreate, ProductResponse
from app.streaming.outbox import enqueue_outbox_event, try_flush_outbox_background
from app.streaming.pipeline import CUSTOMER_TOPIC

router = APIRouter()


@router.get("", response_model=list[ProductResponse])
async def list_products(
    background_tasks: BackgroundTasks,
    q: str | None = None,
    category: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Product)
    if q:
        pattern = f"%{q}%"
        stmt = stmt.where(Product.name.ilike(pattern) | Product.sku.ilike(pattern))
    if category:
        stmt = stmt.where(Product.category == category)
    stmt = stmt.order_by(Product.category, Product.name).offset(offset).limit(limit)
    products = (await db.execute(stmt)).scalars().all()

    if q and q.strip():
        enqueue_outbox_event(
            db,
            topic=CUSTOMER_TOPIC,
            artifact_id="customer-search-v1",
            event_type="customer.search",
            aggregate_type="product_search",
            aggregate_id=q.strip()[:64],
            store_id=None,
            product_id=products[0].id if products else None,
            payload={
                "session_id": "api_search",
                "query": q.strip(),
                "category": category,
                "result_count": len(products),
                "is_synthetic": True,
            },
        )
        await db.commit()
        background_tasks.add_task(try_flush_outbox_background)

    return [ProductResponse.model_validate(p) for p in products]


@router.get("/categories", response_model=list[str])
async def list_categories(db: AsyncSession = Depends(get_db)):
    rows = (
        await db.execute(select(Product.category).distinct().order_by(Product.category))
    ).scalars().all()
    return list(rows)


@router.get("/{product_id}")
async def get_product_detail(
    product_id: uuid.UUID,
    lat: float | None = Query(default=None, ge=-90, le=90),
    lon: float | None = Query(default=None, ge=-180, le=180),
    radius_km: float = Query(default=50.0, gt=0, le=500),
    db: AsyncSession = Depends(get_db),
):
    """Return product details plus per-store availability (with PostGIS distance if lat/lon provided)."""
    prod = (await db.execute(select(Product).where(Product.id == product_id))).scalar_one_or_none()
    if not prod:
        raise HTTPException(status_code=404, detail="Product not found")

    if lat is not None and lon is not None:
        user_geog = ST_GeogFromText(f"POINT({lon} {lat})", srid=4326)
        dist_col = (ST_Distance(Store.location, user_geog) / 1000.0).label("distance_km")
        stmt = (
            select(StoreProduct, Store, dist_col)
            .join(Store, StoreProduct.store_id == Store.id)
            .where(
                StoreProduct.product_id == product_id,
                ST_DWithin(Store.location, user_geog, radius_km * 1000.0),
            )
            .order_by(dist_col.asc())
        )
        rows = (await db.execute(stmt)).all()
        availability = [
            {
                "store_id": str(st.id),
                "store_name": st.name,
                "region": st.region,
                "address": st.address,
                "latitude": st.latitude,
                "longitude": st.longitude,
                "distance_km": round(float(dist), 2),
                "current_stock": sp.current_stock,
                "stock_status": (
                    "out_of_stock"
                    if sp.current_stock == 0
                    else ("low_stock" if sp.current_stock <= sp.reorder_point else "in_stock")
                ),
            }
            for sp, st, dist in rows
        ]
    else:
        stmt = (
            select(StoreProduct, Store)
            .join(Store, StoreProduct.store_id == Store.id)
            .where(StoreProduct.product_id == product_id)
            .order_by(Store.name)
        )
        rows = (await db.execute(stmt)).all()
        availability = [
            {
                "store_id": str(st.id),
                "store_name": st.name,
                "region": st.region,
                "address": st.address,
                "latitude": st.latitude,
                "longitude": st.longitude,
                "distance_km": None,
                "current_stock": sp.current_stock,
                "stock_status": (
                    "out_of_stock"
                    if sp.current_stock == 0
                    else ("low_stock" if sp.current_stock <= sp.reorder_point else "in_stock")
                ),
            }
            for sp, st in rows
        ]

    return {
        "product": ProductResponse.model_validate(prod),
        "availability": availability,
        "data_note": "[SYNTHETIC] Store availability is synthetically seeded.",
    }


@router.post("", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
async def create_product(
    payload: ProductCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("retailer", "admin")),
):
    existing = (
        await db.execute(select(Product).where(Product.sku == payload.sku))
    ).scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=409, detail="SKU already exists")

    prod = Product(
        sku=payload.sku,
        name=payload.name,
        category=payload.category,
        description=payload.description,
        unit_price=payload.unit_price,
        unit_cost=payload.unit_cost,
        demand_pattern=payload.demand_pattern,
        is_synthetic=True,
    )
    db.add(prod)
    await db.commit()
    await db.refresh(prod)
    return ProductResponse.model_validate(prod)
