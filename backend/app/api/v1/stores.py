"""Store & Geospatial Discovery endpoints (PostGIS)."""
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from geoalchemy2.elements import WKTElement
from geoalchemy2.functions import ST_DWithin, ST_Distance, ST_GeogFromText
from sqlalchemy import case, func, select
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
    radius_km: float = Query(default=15.0, ge=2.0, le=25.0),
    region: str | None = None,
    store_type: str | None = None,
    in_stock_only: bool = False,
    limit: int = Query(default=150, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
):
    """
    List active, non-suspended stores. When lat & lon are provided, uses PostGIS
    ST_DWithin & ST_Distance (with GiST spatial index) to filter within radius_km (2-25 km,
    default 15 km) and sort by distance ascending.
    """
    suspended_ids = set(
        (await db.execute(select(StoreVerification.store_id).where(StoreVerification.status == "suspended"))).scalars().all()
    )
    in_stock_subq = (
        select(StoreProduct.store_id)
        .where(StoreProduct.current_stock > StoreProduct.reserved_stock, StoreProduct.is_active.is_(True))
        .distinct()
    )

    if lat is not None and lon is not None:
        user_geog = ST_GeogFromText(f"POINT({lon} {lat})", srid=4326)
        dist_col = (ST_Distance(Store.location, user_geog) / 1000.0).label("distance_km")
        stmt = select(Store, dist_col).where(
            Store.is_active.is_(True),
            ST_DWithin(Store.location, user_geog, radius_km * 1000.0),
        )
        if suspended_ids:
            stmt = stmt.where(~Store.id.in_(suspended_ids))
        if region:
            stmt = stmt.where(Store.region == region)
        if store_type:
            stmt = stmt.where(Store.store_type == store_type)
        if in_stock_only:
            stmt = stmt.where(Store.id.in_(in_stock_subq))
        stmt = stmt.order_by(dist_col.asc()).limit(limit)
        rows = (await db.execute(stmt)).all()
        out = []
        for store, dist in rows:
            resp = StoreResponse.model_validate(store)
            resp.distance_km = round(float(dist), 2)
            out.append(resp)
        return out

    stmt = select(Store).where(Store.is_active.is_(True))
    if suspended_ids:
        stmt = stmt.where(~Store.id.in_(suspended_ids))
    if region:
        stmt = stmt.where(Store.region == region)
    if store_type:
        stmt = stmt.where(Store.store_type == store_type)
    if in_stock_only:
        stmt = stmt.where(Store.id.in_(in_stock_subq))
    stmt = stmt.order_by(Store.name).limit(limit)
    stores = (await db.execute(stmt)).scalars().all()
    return [StoreResponse.model_validate(s) for s in stores]


@router.get("/geojson")
async def stores_geojson(
    lat: float | None = Query(default=None, ge=-90, le=90),
    lon: float | None = Query(default=None, ge=-180, le=180),
    radius_km: float = Query(default=15.0, ge=2.0, le=25.0),
    store_type: str | None = None,
    in_stock_only: bool = False,
    limit: int = Query(default=150, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
):
    """Return GeoJSON FeatureCollection of active, non-suspended stores with live stockout summary."""
    suspended_ids = set(
        (await db.execute(select(StoreVerification.store_id).where(StoreVerification.status == "suspended"))).scalars().all()
    )
    in_stock_subq = (
        select(StoreProduct.store_id)
        .where(StoreProduct.current_stock > StoreProduct.reserved_stock, StoreProduct.is_active.is_(True))
        .distinct()
    )

    if lat is not None and lon is not None:
        user_geog = ST_GeogFromText(f"POINT({lon} {lat})", srid=4326)
        dist_col = (ST_Distance(Store.location, user_geog) / 1000.0).label("distance_km")
        stmt = select(Store, dist_col).where(
            Store.is_active.is_(True),
            ST_DWithin(Store.location, user_geog, radius_km * 1000.0),
        )
        if suspended_ids:
            stmt = stmt.where(~Store.id.in_(suspended_ids))
        if store_type:
            stmt = stmt.where(Store.store_type == store_type)
        if in_stock_only:
            stmt = stmt.where(Store.id.in_(in_stock_subq))
        stmt = stmt.order_by(dist_col.asc()).limit(limit)
        store_rows = (await db.execute(stmt)).all()
    else:
        stmt = select(Store).where(Store.is_active.is_(True))
        if suspended_ids:
            stmt = stmt.where(~Store.id.in_(suspended_ids))
        if store_type:
            stmt = stmt.where(Store.store_type == store_type)
        if in_stock_only:
            stmt = stmt.where(Store.id.in_(in_stock_subq))
        stmt = stmt.order_by(Store.name).limit(limit)
        store_rows = [(s, None) for s in (await db.execute(stmt)).scalars().all()]

    store_ids = [s.id for s, _ in store_rows]
    stats_map: dict[uuid.UUID, tuple[int, int, int]] = {}
    if store_ids:
        agg = (
            await db.execute(
                select(
                    StoreProduct.store_id,
                    func.count(StoreProduct.id).label("total_skus"),
                    func.sum(case((StoreProduct.current_stock == 0, 1), else_=0)).label("oos_count"),
                    func.sum(
                        case(
                            (
                                (StoreProduct.current_stock > 0)
                                & (StoreProduct.current_stock <= StoreProduct.reorder_point),
                                1,
                            ),
                            else_=0,
                        )
                    ).label("low_count"),
                )
                .where(StoreProduct.store_id.in_(store_ids))
                .group_by(StoreProduct.store_id)
            )
        ).all()
        for sid, total_skus, oos_count, low_count in agg:
            stats_map[sid] = (int(total_skus or 0), int(oos_count or 0), int(low_count or 0))

    features = []
    for st, dist in store_rows:
        total_skus, oos_count, low_count = stats_map.get(st.id, (0, 0, 0))
        features.append(
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [st.longitude, st.latitude]},
                "properties": {
                    "id": str(st.id),
                    "name": st.name,
                    "region": st.region,
                    "store_type": st.store_type,
                    "address": st.address,
                    "operating_hours": st.operating_hours,
                    "pickup_supported": st.pickup_supported,
                    "distance_km": round(float(dist), 2) if dist is not None else None,
                    "total_skus": total_skus,
                    "stockout_count": oos_count,
                    "low_stock_count": low_count,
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
