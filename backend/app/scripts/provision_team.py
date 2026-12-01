"""Idempotent 7-member team account provisioning script for STOCKALI production."""
from __future__ import annotations

import argparse
import asyncio
import os
import sys

from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.core.security import hash_password
from app.models import Store, User

TEAM_SPEC = [
    {"username": "team_admin_1", "role": "admin", "retailer_status": None},
    {"username": "team_retailer_1", "role": "retailer", "retailer_status": "approved"},
    {"username": "team_retailer_2", "role": "retailer", "retailer_status": "approved"},
    {"username": "team_retailer_3", "role": "retailer", "retailer_status": "approved"},
    {"username": "team_customer_1", "role": "customer", "retailer_status": None},
    {"username": "team_customer_2", "role": "customer", "retailer_status": None},
    {"username": "team_customer_3", "role": "customer", "retailer_status": None},
]


async def _ensure_store_intelligence_rows(db, store: Store) -> None:
    """Populate data-driven replenishment, discount, and highlight rows from store inventory if missing."""
    from datetime import date, timedelta
    from decimal import Decimal
    from app.models import (
        DiscountRecommendation,
        InventoryBatch,
        PriceRecord,
        Product,
        ReplenishmentRecommendation,
        StoreHighlight,
        StoreProduct,
    )

    sp_rows = (
        await db.execute(
            select(StoreProduct, Product)
            .join(Product, StoreProduct.product_id == Product.id)
            .where(StoreProduct.store_id == store.id)
            .order_by((StoreProduct.current_stock - StoreProduct.reorder_point).asc())
            .limit(12)
        )
    ).all()
    if not sp_rows:
        return

    existing_rep = (
        await db.execute(
            select(ReplenishmentRecommendation.id).where(ReplenishmentRecommendation.store_id == store.id).limit(1)
        )
    ).scalar_one_or_none()
    if not existing_rep:
        for sp, prod in sp_rows[:6]:
            gap = max(5, (sp.reorder_point * 2) - sp.current_stock)
            risk = "critical" if sp.current_stock <= 0 else ("high" if sp.current_stock <= sp.reorder_point else "medium")
            db.add(
                ReplenishmentRecommendation(
                    store_id=store.id,
                    product_id=prod.id,
                    model_tier="F2",
                    current_stock=sp.current_stock,
                    pending_orders=sp.reserved_stock,
                    lead_time_days=3,
                    forecast_demand_lead_time=float(max(4, sp.reorder_point)),
                    safety_stock=float(sp.reorder_point),
                    suggested_reorder_qty=int(gap),
                    days_of_stock_remaining=round(sp.current_stock / max(1.0, sp.reorder_point / 3.0), 1),
                    risk_level=risk,
                    explanation=f"Stock ({sp.current_stock}) vs reorder point ({sp.reorder_point}) with 3-day lead time.",
                    forecast_status="available",
                    is_synthetic=True,
                )
            )

    existing_disc = (
        await db.execute(
            select(DiscountRecommendation.id).where(DiscountRecommendation.store_id == store.id).limit(1)
        )
    ).scalar_one_or_none()
    if not existing_disc:
        for sp, prod in sp_rows[-3:]:
            price = Decimal(str(prod.unit_price or 100))
            cost = Decimal(str(prod.unit_cost or 60))
            db.add(
                DiscountRecommendation(
                    store_id=store.id,
                    product_id=prod.id,
                    current_price=price,
                    purchase_cost=cost,
                    recommended_discount_pct=10.0,
                    expected_revenue=round(float(price) * 0.9 * max(1, min(sp.current_stock, 10)), 2),
                    expected_margin_pct=round(((float(price) * 0.9 - float(cost)) / max(1.0, float(price) * 0.9)) * 100.0, 1),
                    decision_action="discount",
                    reasoning=f"High on-hand stock ({sp.current_stock} units); 10% clearance discount preserves positive margin.",
                    status="pending",
                    is_published=False,
                )
            )

    existing_hl = (
        await db.execute(
            select(StoreHighlight.id).where(StoreHighlight.store_id == store.id).limit(1)
        )
    ).scalar_one_or_none()
    if not existing_hl:
        for idx, (sp, prod) in enumerate(sp_rows[:3]):
            ht = ["fast_moving", "low_price", "high_interest"][idx % 3]
            db.add(
                StoreHighlight(
                    store_id=store.id,
                    product_id=prod.id,
                    highlight_type=ht,
                    reason=f"Selected from {store.name} active inventory ({sp.current_stock} units available).",
                    is_sponsored=False,
                    is_pinned=(idx == 0),
                    status="suggested" if idx > 0 else "approved",
                )
            )


async def _create_team_store(db, owner: User, idx: int) -> Store:
    """Create a dedicated verified store with products for a team retailer without touching retailer1 stores."""
    from decimal import Decimal
    from geoalchemy2.elements import WKTElement
    from app.models import PriceRecord, Product, StoreProduct, StoreVerification

    city_specs = [
        ("Namma Provisions - Viman Nagar", "West", "Pune", 18.5679, 73.9143),
        ("Sunrise Daily Needs - Ranjit Avenue", "North", "Amritsar", 31.6520, 74.8615),
        ("Metro General Stores - Juhu", "West", "Mumbai", 19.0988, 72.8264),
    ]
    name, region, city, lat, lon = city_specs[idx % len(city_specs)]
    st = Store(
        owner_id=owner.id,
        name=name,
        region=region,
        store_type="kirana",
        address=f"Team Store Road, {city}",
        operating_hours="08:00 - 22:00",
        contact_phone=f"+91-980000010{idx + 1}",
        pickup_supported=True,
        is_active=True,
        latitude=lat,
        longitude=lon,
        location=WKTElement(f"POINT({lon} {lat})", srid=4326),
        is_synthetic=True,
    )
    db.add(st)
    await db.flush()
    db.add(
        StoreVerification(
            store_id=st.id,
            business_category="Groceries & Kirana",
            opening_hours="08:00 - 22:00",
            contact_phone=st.contact_phone,
            status="verified",
            verification_badge_note="Verified team QA store.",
        )
    )
    prods = (await db.execute(select(Product).order_by(Product.created_at.asc()).limit(10))).scalars().all()
    for p_idx, prod in enumerate(prods):
        stock = 4 if p_idx < 3 else 18
        db.add(
            StoreProduct(
                store_id=st.id,
                product_id=prod.id,
                current_stock=stock,
                reserved_stock=0,
                reorder_point=8,
                safety_stock=5,
                max_stock_level=60,
                lead_time_days=3,
                is_active=True,
                is_synthetic=True,
            )
        )
        db.add(
            PriceRecord(
                store_id=st.id,
                product_id=prod.id,
                selling_price=Decimal(str(prod.unit_price or 100)),
                purchase_cost=Decimal(str(prod.unit_cost or 65)),
                min_acceptable_price=Decimal(str(prod.unit_cost or 65)),
                discount_pct=0.0,
                is_published=True,
            )
        )
    await db.flush()
    return st


async def provision_team(password: str) -> None:
    async with AsyncSessionLocal() as db:
        from app.models import StoreProduct
        from sqlalchemy import func

        ret1 = (await db.execute(select(User).where(User.username == "retailer1"))).scalar_one_or_none()
        ret1_id = ret1.id if ret1 else None

        # Only consider stores not owned by retailer1 so existing demo/test stores remain untouched
        stmt = (
            select(Store)
            .join(StoreProduct, StoreProduct.store_id == Store.id)
            .group_by(Store.id)
            .order_by(func.count(StoreProduct.id).desc(), Store.created_at.asc())
            .limit(20)
        )
        if ret1_id is not None:
            stmt = stmt.where(Store.owner_id != ret1_id)
        store_rows = (await db.execute(stmt)).scalars().all()

        candidate_idx = 0
        team_ret_idx = 0

        for spec in TEAM_SPEC:
            uname = spec["username"]
            user = (await db.execute(select(User).where(User.username == uname))).scalar_one_or_none()
            if not user:
                user = User(
                    username=uname,
                    hashed_password=hash_password(password),
                    role=spec["role"],
                    retailer_status=spec["retailer_status"],
                    is_active=True,
                )
                db.add(user)
                await db.flush()
                print(f"[CREATED] {uname} (role={spec['role']})")
            else:
                print(f"[EXISTS]  {uname} (role={user.role}, active={user.is_active})")

            if spec["role"] == "retailer":
                existing_owned = (
                    await db.execute(select(Store).where(Store.owner_id == user.id))
                ).scalars().all()
                if not existing_owned:
                    if candidate_idx < len(store_rows):
                        st = store_rows[candidate_idx]
                        st.owner_id = user.id
                        candidate_idx += 1
                    else:
                        st = await _create_team_store(db, user, team_ret_idx)
                    existing_owned = [st]
                    print(f"          assigned store {st.name} ({st.id}) -> {uname}")
                team_ret_idx += 1
                for owned_store in existing_owned:
                    await _ensure_store_intelligence_rows(db, owned_store)

        await db.commit()


async def set_user_active(username: str, active: bool) -> None:
    async with AsyncSessionLocal() as db:
        user = (await db.execute(select(User).where(User.username == username))).scalar_one_or_none()
        if not user:
            print(f"[ERROR] User '{username}' not found.", file=sys.stderr)
            sys.exit(1)
        user.is_active = active
        await db.commit()
        print(f"[UPDATED] {username} is_active={user.is_active}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Provision or manage 7-member STOCKALI team accounts.")
    parser.add_argument("--activate", metavar="USERNAME", help="Activate an existing user account")
    parser.add_argument("--deactivate", metavar="USERNAME", help="Deactivate an existing user account")
    args = parser.parse_args()

    if args.activate:
        asyncio.run(set_user_active(args.activate, True))
        return
    if args.deactivate:
        asyncio.run(set_user_active(args.deactivate, False))
        return

    pw = os.environ.get("TEAM_DEFAULT_PASSWORD", "").strip()
    if len(pw) < 12 or pw.startswith("REPLACE_WITH"):
        print(
            "ERROR: TEAM_DEFAULT_PASSWORD must be set to a strong >=12-char password in the environment.",
            file=sys.stderr,
        )
        sys.exit(1)
    asyncio.run(provision_team(pw))


if __name__ == "__main__":
    main()
