"""Store & Geospatial Discovery endpoints (PostGIS)."""
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from geoalchemy2.elements import WKTElement
from geoalchemy2.functions import ST_DWithin, ST_Distance, ST_GeogFromText
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import require_roles
from app.models import Store, StoreProduct, User
from app.models.platform_v3 import StoreVerification
from app.schemas.store import StoreCreate, StoreResponse

router = APIRouter()


@router.get("", response_model=list[StoreResponse])
async def list_stores(
    lat: float | None = Query(default=None, ge=-90, le=90),
    lon: float | None = Query(default=None, ge=-180, le=180),
    radius_km: float = Query(default=25.0, gt=0, le=500),
    region: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    """
    List stores. When lat & lon are provided, uses PostGIS ST_DWithin & ST_Distance
    to filter within radius_km and sort by distance ascending.
    """
    suspended_ids = set(
        (await db.execute(select(StoreVerification.store_id).where(StoreVerification.status == "suspended"))).scalars().all()
    )
    if lat is not None and lon is not None:
        user_geog = ST_GeogFromText(f"POINT({lon} {lat})", srid=4326)
        dist_col = (ST_Distance(Store.location, user_geog) / 1000.0).label("distance_km")
        stmt = select(Store, dist_col).where(
            ST_DWithin(Store.location, user_geog, radius_km * 1000.0)
        )
        if suspended_ids:
            stmt = stmt.where(~Store.id.in_(suspended_ids))
        if region:
            stmt = stmt.where(Store.region == region)
        stmt = stmt.order_by(dist_col.asc())
        rows = (await db.execute(stmt)).all()
        out = []
        for store, dist in rows:
            resp = StoreResponse.model_validate(store)
            resp.distance_km = round(float(dist), 2)
            out.append(resp)
        return out

    stmt = select(Store)
    if suspended_ids:
        stmt = stmt.where(~Store.id.in_(suspended_ids))
    if region:
        stmt = stmt.where(Store.region == region)
    stmt = stmt.order_by(Store.name)
    stores = (await db.execute(stmt)).scalars().all()
    return [StoreResponse.model_validate(s) for s in stores]


@router.get("/geojson")
async def stores_geojson(db: AsyncSession = Depends(get_db)):
    """Return GeoJSON FeatureCollection of all non-suspended stores with live stockout summary."""
    suspended_ids = set(
        (await db.execute(select(StoreVerification.store_id).where(StoreVerification.status == "suspended"))).scalars().all()
    )
    stmt = select(Store).order_by(Store.name)
    if suspended_ids:
        stmt = stmt.where(~Store.id.in_(suspended_ids))
    stores = (await db.execute(stmt)).scalars().all()
    features = []
    for st in stores:
        total_q = await db.execute(
            select(func.count(StoreProduct.id)).where(StoreProduct.store_id == st.id)
        )
        oos_q = await db.execute(
            select(func.count(StoreProduct.id)).where(
                StoreProduct.store_id == st.id, StoreProduct.current_stock == 0
            )
        )
        low_q = await db.execute(
            select(func.count(StoreProduct.id)).where(
                StoreProduct.store_id == st.id,
                StoreProduct.current_stock > 0,
                StoreProduct.current_stock <= StoreProduct.reorder_point,
            )
        )
        features.append(
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [st.longitude, st.latitude]},
                "properties": {
                    "id": str(st.id),
                    "name": st.name,
                    "region": st.region,
                    "address": st.address,
                    "total_skus": total_q.scalar_one(),
                    "stockout_count": oos_q.scalar_one(),
                    "low_stock_count": low_q.scalar_one(),
                    "data_note": "[SYNTHETIC] Demo store coordinates.",
                },
            }
        )
    return {"type": "FeatureCollection", "features": features}


@router.get("/{store_id}", response_model=StoreResponse)
async def get_store(store_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    store = (await db.execute(select(Store).where(Store.id == store_id))).scalar_one_or_none()
    if not store:
        raise HTTPException(status_code=404, detail="Store not found")
    return StoreResponse.model_validate(store)


@router.post("", response_model=StoreResponse, status_code=status.HTTP_201_CREATED)
async def create_store(
    payload: StoreCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("retailer", "admin")),
):
    store = Store(
        owner_id=current_user.id,
        name=payload.name,
        region=payload.region,
        address=payload.address,
        latitude=payload.latitude,
        longitude=payload.longitude,
        location=WKTElement(f"POINT({payload.longitude} {payload.latitude})", srid=4326),
        is_synthetic=True,
    )
    db.add(store)
    await db.commit()
    await db.refresh(store)
    return StoreResponse.model_validate(store)
