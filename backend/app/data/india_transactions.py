"""Stage 5: Deterministic Indian Customer Accounts, Shopping Lists & Pickup Lifecycle Generator."""
from __future__ import annotations

import argparse
import asyncio
import json
from decimal import Decimal

import numpy as np
from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.core.security import hash_password
from app.data.india_config import DATASET_VERSION, ScaleConfig, det_uuid, get_scale_config, get_seed
from app.models.geography import IndiaLocality
from app.models.inventory import StoreProduct
from app.models.platform_v3 import (
    CustomerProfile,
    PickupRequest,
    PickupRequestItem,
    PriceRecord,
    ShoppingList,
    ShoppingListItem,
    StockMovement,
)
from app.models.store import Store
from app.models.user import User

PICKUP_OUTCOMES = ("collected", "collected", "collected", "ready", "accepted", "submitted", "cancelled")


async def generate_transactions(session: AsyncSession, cfg: ScaleConfig, seed: int) -> dict:
    rng = np.random.default_rng(seed + 404)

    locs = (await session.execute(select(IndiaLocality).order_by(IndiaLocality.name))).scalars().all()
    if not locs:
        raise RuntimeError("No Indian localities found. Run india_geography first.")

    stores = (
        await session.execute(
            select(Store).where(Store.dataset_version == DATASET_VERSION, Store.locality_id.isnot(None)).order_by(Store.name)
        )
    ).scalars().all()
    if not stores:
        raise RuntimeError("No Indian stores found. Run india_stores first.")

    # Map locality_id -> stores in that locality (fallback to all stores)
    stores_by_loc: dict = {}
    for st in stores:
        stores_by_loc.setdefault(st.locality_id, []).append(st)

    # Preload store listings + prices
    sp_rows = (
        await session.execute(
            select(StoreProduct, PriceRecord.selling_price)
            .join(Store, StoreProduct.store_id == Store.id)
            .outerjoin(
                PriceRecord,
                (PriceRecord.store_id == StoreProduct.store_id) & (PriceRecord.product_id == StoreProduct.product_id),
            )
            .where(Store.dataset_version == DATASET_VERSION)
        )
    ).all()
    listings_by_store: dict = {}
    for sp, price in sp_rows:
        listings_by_store.setdefault(sp.store_id, []).append([sp, float(price or 50.0)])

    shared_pw_hash = hash_password("stockali123")
    user_rows, prof_rows = [], []

    for c_idx in range(1, cfg.target_customers + 1):
        loc = locs[(c_idx - 1) % len(locs)]
        uname = f"ind_cust_{c_idx:05d}"
        uid = det_uuid("user", uname)
        clat = round(loc.centroid_lat + float(rng.uniform(-0.008, 0.008)), 6)
        clon = round(loc.centroid_lon + float(rng.uniform(-0.008, 0.008)), 6)
        user_rows.append({
            "id": uid,
            "username": uname,
            "hashed_password": shared_pw_hash,
            "role": "customer",
            "retailer_status": None,
            "is_active": True,
        })
        prof_rows.append({
            "id": det_uuid("cust_profile", uid),
            "user_id": uid,
            "preferred_language": "en",
            "phone": f"+91-0001-{c_idx:06d}",
            "email": f"{uname}@synthetic.stockali.local",
            "phone_verified": True,
            "email_verified": True,
            "search_radius_km": 15.0,
            "default_lat": clat,
            "default_lon": clon,
            "saved_locations_json": json.dumps([{"label": loc.name, "lat": clat, "lon": clon}]),
        })

    for model, data in ((User, user_rows), (CustomerProfile, prof_rows)):
        for i in range(0, len(data), cfg.batch_size):
            await session.execute(pg_insert(model).values(data[i : i + cfg.batch_size]).on_conflict_do_nothing())
    await session.commit()

    # Build shopping lists & pickup requests with strict stock/reservation invariants
    sl_rows, sli_rows = [], []
    pk_rows, pki_rows, mv_rows = [], [], []
    reserved_deltas: dict = {}
    deducted_deltas: dict = {}

    for sl_idx in range(1, cfg.target_shopping_lists + 1):
        c_idx = ((sl_idx - 1) % cfg.target_customers) + 1
        uid = det_uuid("user", f"ind_cust_{c_idx:05d}")
        loc = locs[(c_idx - 1) % len(locs)]
        cand_stores = stores_by_loc.get(loc.id) or stores
        st = cand_stores[int(rng.integers(0, len(cand_stores)))]
        st_listings = listings_by_store.get(st.id, [])
        if not st_listings:
            continue

        is_pickup = sl_idx <= cfg.target_pickups
        sl_id = det_uuid("shopping_list", sl_idx)
        sl_rows.append({
            "id": sl_id,
            "user_id": uid,
            "store_id": st.id,
            "title": f"Household List #{sl_idx}",
            "shopkeeper_notes": "[SYNTHETIC] Regular household order" if is_pickup else None,
            "allow_substitutions": True,
            "status": "submitted" if is_pickup else "draft",
        })

        n_items = min(len(st_listings), int(rng.integers(2, 5)))
        chosen = rng.choice(len(st_listings), size=n_items, replace=False)

        outcome = PICKUP_OUTCOMES[sl_idx % len(PICKUP_OUTCOMES)] if is_pickup else None
        pk_id = det_uuid("pickup_request", sl_idx) if is_pickup else None
        est_total = 0.0
        pk_items_tmp = []

        for l_idx in chosen:
            sp, unit_p = st_listings[int(l_idx)]
            qty = int(rng.integers(1, 3))
            avail = sp.current_stock - sp.reserved_stock
            sli_rows.append({
                "id": det_uuid("sli", sl_id, sp.product_id),
                "shopping_list_id": sl_id,
                "product_id": sp.product_id,
                "quantity": qty,
                "listed_price": Decimal(f"{unit_p:.2f}"),
            })
            if not is_pickup:
                continue

            if outcome in ("accepted", "ready") and avail >= qty:
                sp.reserved_stock += qty
                reserved_deltas[sp.id] = reserved_deltas.get(sp.id, 0) + qty
                c_qty, i_status = qty, "confirmed"
            elif outcome == "collected" and avail >= qty:
                sp.current_stock -= qty
                deducted_deltas[sp.id] = deducted_deltas.get(sp.id, 0) + qty
                c_qty, i_status = qty, "confirmed"
                mv_rows.append({
                    "id": det_uuid("stock_mv", pk_id, sp.product_id, "sale"),
                    "store_id": st.id,
                    "product_id": sp.product_id,
                    "movement_type": "sale",
                    "quantity_delta": -qty,
                    "reason": f"[SYNTHETIC] Pickup collected {pk_id}",
                    "created_by": "india-ecosystem-seed",
                })
            elif outcome in ("submitted", "cancelled"):
                c_qty, i_status = 0, "pending"
            else:
                c_qty, i_status = 0, "unavailable"

            est_total += unit_p * qty
            pk_items_tmp.append({
                "id": det_uuid("pki", pk_id, sp.product_id),
                "pickup_request_id": pk_id,
                "product_id": sp.product_id,
                "requested_qty": qty,
                "confirmed_qty": c_qty,
                "unit_price": Decimal(f"{unit_p:.2f}"),
                "item_status": i_status,
            })

        if is_pickup and pk_items_tmp:
            pki_rows.extend(pk_items_tmp)
            stock_reserved = outcome in ("accepted", "ready")
            stock_released = outcome in ("collected", "cancelled")
            pk_rows.append({
                "id": pk_id,
                "shopping_list_id": sl_id,
                "user_id": uid,
                "store_id": st.id,
                "status": outcome,
                "estimated_total": Decimal(f"{est_total:.2f}"),
                "payment_mode": "pay_at_store",
                "stock_reserved": stock_reserved,
                "stock_released": stock_released,
                "status_history_json": json.dumps([{"status": outcome, "note": "[SYNTHETIC] lifecycle"}]),
            })

    for model, data in (
        (ShoppingList, sl_rows),
        (ShoppingListItem, sli_rows),
        (PickupRequest, pk_rows),
        (PickupRequestItem, pki_rows),
        (StockMovement, mv_rows),
    ):
        for i in range(0, len(data), cfg.batch_size):
            await session.execute(pg_insert(model).values(data[i : i + cfg.batch_size]).on_conflict_do_nothing())

    # Apply stock & reservation updates atomically in bulk via UNNEST respecting CHECK constraints
    if reserved_deltas:
        r_ids = list(reserved_deltas.keys())
        r_vals = [int(reserved_deltas[k]) for k in r_ids]
        await session.execute(
            text(
                """
                UPDATE store_products sp
                SET reserved_stock = sp.reserved_stock + v.delta, updated_at = now()
                FROM (SELECT unnest(CAST(:ids AS uuid[])) AS id, unnest(CAST(:deltas AS int[])) AS delta) v
                WHERE sp.id = v.id AND sp.reserved_stock + v.delta <= sp.current_stock
                """
            ),
            {"ids": r_ids, "deltas": r_vals},
        )
    if deducted_deltas:
        d_ids = list(deducted_deltas.keys())
        d_vals = [int(deducted_deltas[k]) for k in d_ids]
        await session.execute(
            text(
                """
                UPDATE store_products sp
                SET current_stock = sp.current_stock - v.delta, updated_at = now()
                FROM (SELECT unnest(CAST(:ids AS uuid[])) AS id, unnest(CAST(:deltas AS int[])) AS delta) v
                WHERE sp.id = v.id AND sp.current_stock - v.delta >= sp.reserved_stock
                """
            ),
            {"ids": d_ids, "deltas": d_vals},
        )
    await session.commit()

    return {
        "customers": len(user_rows),
        "shopping_lists": len(sl_rows),
        "pickup_requests": len(pk_rows),
        "pickup_items": len(pki_rows),
    }


async def _main() -> None:
    parser = argparse.ArgumentParser(description="Generate STOCKALI Indian Customers, Lists & Pickups")
    parser.add_argument("--scale", default=None)
    parser.add_argument("--seed", type=int, default=None)
    args = parser.parse_args()
    cfg = get_scale_config(args.scale)
    seed = get_seed(args.seed)
    async with AsyncSessionLocal() as session:
        summary = await generate_transactions(session, cfg, seed)
    print(json.dumps({"stage": "india_transactions", "scale": cfg.scale, "seed": seed, **summary}))


if __name__ == "__main__":
    asyncio.run(_main())
