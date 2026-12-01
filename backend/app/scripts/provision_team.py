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
                    await db.execute(select(Store.id).where(Store.owner_id == user.id))
                ).scalars().all()
                if not existing_owned and candidate_idx < len(store_rows):
                    st = store_rows[candidate_idx]
                    st.owner_id = user.id
                    print(f"          assigned store {st.name} ({st.id}) -> {uname}")
                    candidate_idx += 1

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
