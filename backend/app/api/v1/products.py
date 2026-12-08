"""Product Catalog & Availability Discovery endpoints."""
import asyncio
from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from app.lakehouse.storage import get_private_object
from geoalchemy2.functions import ST_DWithin, ST_Distance, ST_GeogFromText
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import require_roles, require_store_access
from app.models import CustomerEvent, Product, Store, StoreProduct, User
from app.models.platform_v3 import PriceRecord, StoreVerification
from app.schemas.product import ProductCreate, ProductResponse

router = APIRouter()


@router.get("", response_model=list[ProductResponse])
async def list_products(
    q: str | None = None,
    category: str | None = None,
    new_arrivals: bool = False,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    """Read-only product catalog search (name, brand, model, barcode, SKU, category, alternate names + typo tolerance)."""
    stmt = select(Product)
    if q:
        pattern = f"%{q}%"
        stmt = stmt.where(
            Product.name.ilike(pattern)
            | Product.sku.ilike(pattern)
            | Product.category.ilike(pattern)
            | Product.brand.ilike(pattern)
            | Product.model_name.ilike(pattern)
            | Product.barcode.ilike(pattern)
            | Product.alternate_names.ilike(pattern)
        )
    if category:
        stmt = stmt.where(Product.category == category)
    if new_arrivals:
        stmt = stmt.order_by(Product.created_at.desc(), Product.name)
    else:
        stmt = stmt.order_by(Product.category, Product.name)
    stmt = stmt.offset(offset).limit(limit)
    products = (await db.execute(stmt)).scalars().all()

    # Typo-tolerant fallback (read-only) when exact ILIKE finds nothing
    if q and not products and len(q.strip()) >= 3:
        ql = q.strip().lower()
        all_prods = (await db.execute(select(Product))).scalars().all()
        scored = []
        for p in all_prods:
            if category and p.category != category:
                continue
            cand = f"{p.name} {p.brand or ''} {p.alternate_names or ''}".lower()
            ratio = max(
                SequenceMatcher(None, ql, p.name.lower()).ratio(),
                max((SequenceMatcher(None, ql, w).ratio() for w in cand.split()), default=0.0),
            )
            if ratio >= 0.55:
                scored.append((ratio, p))
        scored.sort(key=lambda x: x[0], reverse=True)
        products = [p for _, p in scored[offset : offset + limit]]

    return [ProductResponse.model_validate(p) for p in products]


@router.get("/categories", response_model=list[str])
async def list_categories(db: AsyncSession = Depends(get_db)):
    rows = (
        await db.execute(select(Product.category).distinct().order_by(Product.category))
    ).scalars().all()
    return list(rows)


@router.get("/autocomplete")
async def autocomplete_products(
    q: str = Query(min_length=1, max_length=64),
    db: AsyncSession = Depends(get_db),
):
    """Read-only autocomplete suggestions across name, brand, model, SKU, barcode."""
    pat = f"%{q.strip()}%"
    rows = (
        await db.execute(
            select(Product)
            .where(
                Product.name.ilike(pat)
                | Product.brand.ilike(pat)
                | Product.sku.ilike(pat)
                | Product.barcode.ilike(pat)
                | Product.model_name.ilike(pat)
            )
            .order_by(Product.name)
            .limit(8)
        )
    ).scalars().all()
    return [
        {
            "id": str(p.id),
            "name": p.name,
            "brand": p.brand,
            "category": p.category,
            "sku": p.sku,
            "barcode": p.barcode,
        }
        for p in rows
    ]


@router.get("/popular-searches")
async def popular_searches(db: AsyncSession = Depends(get_db)):
    """Top searched products from aggregated CustomerEvent search/oos_search signals."""
    rows = (
        await db.execute(
            select(
                Product.id,
                Product.name,
                Product.category,
                func.count(CustomerEvent.id).label("search_count"),
            )
            .join(CustomerEvent, CustomerEvent.product_id == Product.id)
            .where(CustomerEvent.event_type.in_(["search", "oos_search"]))
            .group_by(Product.id, Product.name, Product.category)
            .order_by(func.count(CustomerEvent.id).desc())
            .limit(8)
        )
    ).all()
    return [
        {"product_id": str(r[0]), "name": r[1], "category": r[2], "search_count": int(r[3])}
        for r in rows
    ]


@router.get("/compare")
async def compare_product_prices(
    product_id: uuid.UUID,
    lat: float = Query(default=12.9716, ge=-90, le=90),
    lon: float = Query(default=77.5946, ge=-180, le=180),
    max_price: float | None = Query(default=None, gt=0),
    max_distance_km: float = Query(default=50.0, gt=0, le=500),
    verified_only: bool = False,
    in_stock_only: bool = False,
    sort_by: str = Query(default="price", pattern="^(price|distance|stock)$"),
    db: AsyncSession = Depends(get_db),
):
    """Shop-to-shop price & stock freshness comparison with lowest-price badge."""
    prod = (await db.execute(select(Product).where(Product.id == product_id))).scalar_one_or_none()
    if not prod:
        raise HTTPException(status_code=404, detail="Product not found")

    user_geog = ST_GeogFromText(f"POINT({lon} {lat})", srid=4326)
    dist_col = (ST_Distance(Store.location, user_geog) / 1000.0).label("distance_km")
    rows = (
        await db.execute(
            select(StoreProduct, Store, dist_col)
            .join(Store, StoreProduct.store_id == Store.id)
            .where(StoreProduct.product_id == product_id, ST_DWithin(Store.location, user_geog, max_distance_km * 1000.0))
        )
    ).all()

    sv_rows = (await db.execute(select(StoreVerification))).scalars().all()
    sv_map = {sv.store_id: sv for sv in sv_rows}
    pr_rows = (await db.execute(select(PriceRecord).where(PriceRecord.product_id == product_id))).scalars().all()
    pr_map = {pr.store_id: pr for pr in pr_rows}

    stale_cutoff = datetime.now(timezone.utc) - timedelta(hours=48)
    items = []
    for sp, store, dist in rows:
        sv = sv_map.get(store.id)
        if sv and sv.status == "suspended":
            continue
        pr = pr_map.get(store.id)
        if pr and not pr.is_published:
            pr = None
        is_verified = (sv.status == "verified") if sv else True
        if verified_only and not is_verified:
            continue
        if in_stock_only and sp.current_stock <= 0:
            continue
        base_price = float(pr.selling_price) if pr else float(prod.unit_price)
        disc_pct = float(pr.discount_pct) if pr else 0.0
        eff_price = round(base_price * (1.0 - disc_pct / 100.0), 2)
        if max_price is not None and eff_price > max_price:
            continue
        stock_status = (
            "unconfirmed"
            if not sp.is_active
            else ("out_of_stock" if sp.current_stock == 0 else ("low_stock" if sp.current_stock <= sp.reorder_point else "in_stock"))
        )
        # Normalize unit price per 100g/100ml or per 1pc when pack_size/unit_measure is parseable
        import re as _re
        unit_price_norm = None
        unit_label = None
        raw_pack = f"{prod.pack_size or ''} {prod.unit_measure or ''}".lower()
        m_g = _re.search(r"(\d+(?:\.\d+)?)\s*(kg|g|l|ml)\b", raw_pack)
        if m_g:
            qty_val = float(m_g.group(1))
            unit = m_g.group(2)
            if unit in ("kg", "l"):
                qty_val *= 1000.0
                unit = "g" if unit == "kg" else "ml"
            if qty_val > 0:
                unit_price_norm = round((eff_price / qty_val) * 100.0, 2)
                unit_label = f"per 100{unit}"
        items.append(
            {
                "store_id": str(store.id),
                "store_name": store.name,
                "region": store.region,
                "distance_km": round(float(dist), 2),
                "listed_price": base_price,
                "discount_pct": disc_pct,
                "effective_price": eff_price,
                "unit_price_normalized": unit_price_norm,
                "unit_price_label": unit_label,
                "pack_size": prod.pack_size or "Standard",
                "unit_measure": prod.unit_measure or "1pc",
                "current_stock": sp.current_stock,
                "stock_status": stock_status,
                "verified_status": sv.status if sv else "verified",
                "is_stale": sp.updated_at < stale_cutoff if sp.updated_at else False,
                "last_updated": sp.updated_at.isoformat() if sp.updated_at else None,
                "price_updated_at": pr.updated_at.isoformat() if pr else None,
                "lowest_price_flag": False,
            }
        )

    if items:
        min_p = min(x["effective_price"] for x in items)
        for x in items:
            if x["effective_price"] == min_p and len(items) >= 2:
                x["lowest_price_flag"] = True

    if sort_by == "distance":
        items.sort(key=lambda x: x["distance_km"])
    elif sort_by == "stock":
        items.sort(key=lambda x: x["current_stock"], reverse=True)
    else:
        items.sort(key=lambda x: (x["effective_price"], x["distance_km"]))

    return {
        "product": {
            "id": str(prod.id),
            "name": prod.name,
            "brand": prod.brand,
            "model_name": prod.model_name,
            "barcode": prod.barcode,
            "category": prod.category,
        },
        "comparison_coverage_count": len(items),
        "items": items,
    }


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
    if payload.store_id is not None:
        await require_store_access(db, current_user, payload.store_id)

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
        owner_store_id=payload.store_id,
        is_store_specific=payload.store_id is not None,
        is_synthetic=True,
    )
    db.add(prod)
    await db.commit()
    await db.refresh(prod)
    return ProductResponse.model_validate(prod)


@router.get("/{product_id}/image")
async def get_product_image(product_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    """Serve uploaded product image securely with nosniff headers."""
    prod = (await db.execute(select(Product).where(Product.id == product_id))).scalar_one_or_none()
    if not prod or not prod.image_url or not (prod.image_url.startswith("s3://") or prod.image_url.startswith("local://")):
        raise HTTPException(status_code=404, detail="Product image not found")
    blob = await asyncio.to_thread(get_private_object, prod.image_url)
    if blob is None:
        raise HTTPException(status_code=404, detail="Product image unavailable")
    ext = prod.image_url.rsplit(".", 1)[-1].lower()
    mime = "image/png" if ext == "png" else "image/webp" if ext == "webp" else "image/jpeg"
    return Response(content=blob, media_type=mime, headers={"X-Content-Type-Options": "nosniff"})
