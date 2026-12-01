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


async def provision_team(password: str) -> None:
    async with AsyncSessionLocal() as db:
        from app.models import StoreProduct
        from sqlalchemy import func

        # Prefer stores that have inventory so each team retailer has live products/operations
        store_rows = (
            await db.execute(
                select(Store)
                .join(StoreProduct, StoreProduct.store_id == Store.id)
                .group_by(Store.id)
                .order_by(func.count(StoreProduct.id).desc(), Store.created_at.asc())
                .limit(20)
            )
        ).scalars().all()
        if not store_rows:
            store_rows = (await db.execute(select(Store).order_by(Store.created_at.asc()).limit(10))).scalars().all()

        # Keep first store for retailer1; assign subsequent stores to team_retailer_1..3 if they own none
        candidate_idx = 1 if len(store_rows) > 3 else 0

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
                if not existing_owned and candidate_idx < len(store_rows):
                    st = store_rows[candidate_idx]
                    st.owner_id = user.id
                    existing_owned = [st]
                    print(f"          assigned store {st.name} ({st.id}) -> {uname}")
                    candidate_idx += 1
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
