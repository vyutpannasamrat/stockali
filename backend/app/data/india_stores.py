"""Stage 2: Deterministic Synthetic Indian Retailer Owners & Stores Generator."""
from __future__ import annotations

import argparse
import asyncio
import json
import math

import numpy as np
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.core.security import hash_password
from app.data.india_config import DATASET_VERSION, ScaleConfig, det_uuid, get_scale_config, get_seed
from app.models.geography import IndiaCity, IndiaLocality, IndiaState
from app.models.platform_v3 import StoreStaff, StoreVerification
from app.models.store import Store
from app.models.user import User

STORE_TYPES = (
    "kirana",
    "supermarket",
    "mini_supermarket",
    "general_provisions",
    "fruit_vegetable",
    "dairy_bakery",
    "convenience",
    "specialty_grocery",
)

NAME_PREFIXES = (
    "Sri Lakshmi",
    "Vijay",
    "City",
    "Green Basket",
    "Krishna",
    "Fresh Corner",
    "Annapurna",
    "Namma",
    "Apna",
    "Metro",
    "Swadeshi",
    "Shree Ganesh",
    "Balaji",
    "Deccan",
    "Sunrise",
    "Kaveri",
)

TYPE_SUFFIXES = {
    "kirana": ("Kirana Mart", "Kirana & Provisions"),
    "supermarket": ("Supermarket", "Hyper Fresh Mart"),
    "mini_supermarket": ("Mini Supermarket", "Express Mart"),
    "general_provisions": ("General Stores", "Provisions"),
    "fruit_vegetable": ("Fresh Produce", "Fruit & Veg Mart"),
    "dairy_bakery": ("Dairy & Bakery", "Daily Dairy Hub"),
    "convenience": ("Daily Needs", "24x7 Convenience"),
    "specialty_grocery": ("Organic & Pantry", "Specialty Grocers"),
}

HOURS_BY_TYPE = {
    "kirana": "07:00-22:00",
    "supermarket": "08:00-23:00",
    "mini_supermarket": "08:00-22:30",
    "general_provisions": "07:30-21:30",
    "fruit_vegetable": "06:30-21:00",
    "dairy_bakery": "06:00-21:30",
    "convenience": "07:00-23:30",
    "specialty_grocery": "09:00-21:30",
}


async def generate_stores(session: AsyncSession, cfg: ScaleConfig, seed: int) -> dict:
    rng = np.random.default_rng(seed + 101)
    rows = (
        await session.execute(
            select(IndiaLocality, IndiaCity, IndiaState)
            .join(IndiaCity, IndiaLocality.city_id == IndiaCity.id)
            .join(IndiaState, IndiaCity.state_id == IndiaState.id)
            .order_by(IndiaState.code, IndiaCity.name, IndiaLocality.name)
        )
    ).all()
    if not rows:
        raise RuntimeError("No Indian localities found. Run india_geography first.")

    # Weight target stores by urban density so metros/high-density localities get more stores
    weights = np.array([3.0 if loc.urban_density == "high" else 1.8 if loc.urban_density == "medium" else 1.0 for loc, _, _ in rows])
    weights = weights / weights.sum()
    alloc = np.maximum(1, np.floor(weights * cfg.target_stores).astype(int))
    while alloc.sum() < cfg.target_stores:
        idx = int(rng.integers(0, len(rows)))
        alloc[idx] += 1

    # Single valid bcrypt hash reused for bulk synthetic accounts (deterministic & fast)
    shared_pw_hash = hash_password("stockali123")

    user_rows, store_rows, verif_rows, staff_rows = [], [], [], []
    store_counter = 0

    for (loc, city, state), count in zip(rows, alloc):
        for j in range(int(count)):
            store_counter += 1
            stype = STORE_TYPES[(store_counter + j) % len(STORE_TYPES)]
            prefix = NAME_PREFIXES[(store_counter * 3 + j) % len(NAME_PREFIXES)]
            suffix = TYPE_SUFFIXES[stype][j % 2]
            store_name = f"{prefix} {suffix} - {loc.name}"
            if len(store_name) > 124:
                store_name = store_name[:124]

            # Keep store within ~0.2 - 1.5 km of locality centroid
            dist_km = float(rng.uniform(0.2, 1.5))
            angle = float(rng.uniform(0, 2.0 * math.pi))
            slat = round(loc.centroid_lat + (dist_km / 111.0) * math.sin(angle), 6)
            slon = round(
                loc.centroid_lon + (dist_km / (111.0 * max(math.cos(math.radians(loc.centroid_lat)), 0.2))) * math.cos(angle),
                6,
            )

            # Distinct synthetic retailer owner per store (1:1 or small multi-store)
            owner_idx = store_counter if (store_counter % 5 != 0) else max(1, store_counter - 1)
            owner_username = f"ind_ret_{owner_idx:04d}"
            owner_id = det_uuid("user", owner_username)
            if owner_idx == store_counter:
                user_rows.append({
                    "id": owner_id,
                    "username": owner_username,
                    "hashed_password": shared_pw_hash,
                    "role": "retailer",
                    "retailer_status": "approved",
                    "is_active": True,
                })

            store_id = det_uuid("store", state.code, city.name, loc.name, j)
            store_rows.append({
                "id": store_id,
                "owner_id": owner_id,
                "locality_id": loc.id,
                "name": store_name,
                "region": f"{city.name}, {state.code}",
                "store_type": stype,
                "address": f"Plot {10 + (store_counter % 190)}, {loc.name}, {city.name} {loc.pincode}",
                "operating_hours": HOURS_BY_TYPE[stype],
                "contact_phone": f"+91-0000-{store_counter:06d}",
                "pickup_supported": True,
                "is_active": True,
                "dataset_version": DATASET_VERSION,
                "latitude": slat,
                "longitude": slon,
                "location": f"SRID=4326;POINT({slon} {slat})",
                "is_synthetic": True,
            })
            verif_rows.append({
                "id": det_uuid("store_verif", store_id),
                "store_id": store_id,
                "business_category": stype.replace("_", " ").title(),
                "opening_hours": HOURS_BY_TYPE[stype],
                "contact_phone": f"+91-0000-{store_counter:06d}",
                "pickup_supported": True,
                "status": "verified",
                "verification_badge_note": f"[SYNTHETIC] Verified Indian retail store ({state.code}-{store_counter:05d}).",
                "documents_json": f'[{{"type":"synthetic_gst","id":"29SYNTH{store_counter:05d}Z1"}}]',
            })
            staff_rows.append({
                "id": det_uuid("store_staff", store_id, owner_id),
                "store_id": store_id,
                "user_id": owner_id,
                "staff_name": f"Owner {owner_username}",
                "staff_email": f"{owner_username}@synthetic.stockali.local",
                "role": "owner",
                "permissions_json": '["inventory","prices","pickups","analytics"]',
                "status": "active",
            })

    for model, data in (
        (User, user_rows),
        (Store, store_rows),
        (StoreVerification, verif_rows),
        (StoreStaff, staff_rows),
    ):
        for i in range(0, len(data), cfg.batch_size):
            await session.execute(pg_insert(model).values(data[i : i + cfg.batch_size]).on_conflict_do_nothing())
    await session.commit()

    return {"retailer_owners": len(user_rows), "stores": len(store_rows)}


async def _main() -> None:
    parser = argparse.ArgumentParser(description="Generate STOCKALI Indian Synthetic Stores")
    parser.add_argument("--scale", default=None)
    parser.add_argument("--seed", type=int, default=None)
    args = parser.parse_args()
    cfg = get_scale_config(args.scale)
    seed = get_seed(args.seed)
    async with AsyncSessionLocal() as session:
        summary = await generate_stores(session, cfg, seed)
    print(json.dumps({"stage": "india_stores", "scale": cfg.scale, "seed": seed, **summary}))


if __name__ == "__main__":
    asyncio.run(_main())
