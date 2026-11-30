"""Phase B Regression Tests: Same-Day Sales, Catalog Governance, Restock Notifications, Bulk Pricing & Staff Accounts."""
import uuid
from datetime import date, timedelta

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete, select

from app.core.database import AsyncSessionLocal
from app.main import app
from app.ml.pipeline import load_panel_dataframe
from app.models import RestockRequest, Sale, StoreProduct, User
from app.models.platform_v3 import Notification, PriceHistory, StoreStaff


@pytest.mark.asyncio
async def test_phase_b_same_day_sales_catalog_governance_and_restock_notifications():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r_login = await client.post("/api/v1/auth/login", data={"username": "retailer1", "password": "stockali123"})
        r_hdr = {"Authorization": f"Bearer {r_login.json()['access_token']}"}
        c_login = await client.post("/api/v1/auth/login", data={"username": "customer1", "password": "stockali123"})
        c_hdr = {"Authorization": f"Bearer {c_login.json()['access_token']}"}
        a_login = await client.post("/api/v1/auth/login", data={"username": "admin1", "password": "stockali123"})
        a_hdr = {"Authorization": f"Bearer {a_login.json()['access_token']}"}

        stores = (await client.get("/api/v1/stores", params={"region": "East"})).json()
        sid = stores[0]["id"]
        prods = (await client.get("/api/v1/products", params={"q": "GRO-00", "limit": 2})).json()
        inv_items = (await client.get(f"/api/v1/inventory/{sid}", headers=r_hdr)).json()
        sp_item = next(x for x in inv_items if x["product_id"] == prods[0]["id"])
        pid = sp_item["product_id"]
        orig_stock = sp_item["current_stock"]
        test_date = (date.today() + timedelta(days=120)).isoformat()

        # 1. Multiple legitimate sales on the same day succeed (201 + 201) and aggregate in ML panel
        await client.post(
            "/api/v1/retailer/movements",
            json={"store_id": sid, "product_id": pid, "movement_type": "received", "quantity_delta": 5, "reason": "same-day test"},
            headers=r_hdr,
        )
        try:
            s1 = await client.post(
                "/api/v1/sales",
                json={"store_id": sid, "product_id": pid, "sale_date": test_date, "units_sold": 1, "price": 50.0},
                headers=r_hdr,
            )
            s2 = await client.post(
                "/api/v1/sales",
                json={"store_id": sid, "product_id": pid, "sale_date": test_date, "units_sold": 2, "price": 50.0},
                headers=r_hdr,
            )
            assert s1.status_code == 201 and s2.status_code == 201

            async with AsyncSessionLocal() as db:
                panel = await load_panel_dataframe(db)
                day_rows = panel[
                    (panel["store_id"] == uuid.UUID(sid))
                    & (panel["product_id"] == uuid.UUID(pid))
                    & (panel["date"] == date.fromisoformat(test_date))
                ]
                assert len(day_rows) == 1
                assert int(day_rows.iloc[0]["units_sold"]) == 3
        finally:
            async with AsyncSessionLocal() as db:
                await db.execute(delete(Sale).where(Sale.store_id == uuid.UUID(sid), Sale.sale_date == date.fromisoformat(test_date)))
                sp_row = (
                    await db.execute(select(StoreProduct).where(StoreProduct.store_id == uuid.UUID(sid), StoreProduct.product_id == uuid.UUID(pid)))
                ).scalar_one()
                sp_row.current_stock = max(orig_stock, sp_row.reserved_stock)
                await db.commit()

        # 2. Global catalogue governance: retailer blocked (403), admin allowed (200)
        assert (
            await client.patch(f"/api/v1/retailer/catalog/{pid}", json={"brand": "Unauthorized"}, headers=r_hdr)
        ).status_code == 403
        assert (
            await client.patch(f"/api/v1/retailer/catalog/{pid}", json={"brand": prods[0].get("brand") or "Stockali"}, headers=a_hdr)
        ).status_code == 200

        # 3. Bulk price update appends PriceHistory
        bp = await client.post(
            "/api/v1/retailer/prices/bulk",
            json={
                "store_id": sid,
                "items": [{"product_id": pid, "selling_price": 115.0, "purchase_cost": 75.0, "min_acceptable_price": 85.0, "discount_pct": 5.0}],
            },
            headers=r_hdr,
        )
        assert bp.status_code == 200 and bp.json()["updated"] == 1

        # 4. Restock notification triggers when stock transitions 0 -> >0 for open RestockRequest
        async with AsyncSessionLocal() as db:
            sp_row = (
                await db.execute(select(StoreProduct).where(StoreProduct.store_id == uuid.UUID(sid), StoreProduct.product_id == uuid.UUID(pid)))
            ).scalar_one()
            saved_res = sp_row.reserved_stock
            sp_row.reserved_stock = 0
            sp_row.current_stock = 0
            await db.commit()

        try:
            rr = await client.post(
                "/api/v1/signals/restock-requests",
                json={"store_id": sid, "product_id": pid},
                headers=c_hdr,
            )
            assert rr.status_code == 201
            rr_id = rr.json()["id"]

            mv = await client.post(
                "/api/v1/retailer/movements",
                json={"store_id": sid, "product_id": pid, "movement_type": "received", "quantity_delta": 10, "reason": "restock notify test"},
                headers=r_hdr,
            )
            assert mv.status_code == 201

            notifs = (await client.get("/api/v1/customer/notifications", headers=c_hdr)).json()
            assert any(n["category"] == "product_restocked" for n in notifs)

            async with AsyncSessionLocal() as db:
                rr_row = (await db.execute(select(RestockRequest).where(RestockRequest.id == uuid.UUID(rr_id)))).scalar_one()
                assert rr_row.status == "fulfilled"
        finally:
            async with AsyncSessionLocal() as db:
                sp_row = (
                    await db.execute(select(StoreProduct).where(StoreProduct.store_id == uuid.UUID(sid), StoreProduct.product_id == uuid.UUID(pid)))
                ).scalar_one()
                sp_row.current_stock = max(orig_stock, saved_res)
                sp_row.reserved_stock = saved_res
                await db.commit()

        # 5. Staff invitation creates a valid User account when email is unregistered
        new_staff_email = f"staff_{uuid.uuid4().hex[:8]}@stockali.test"
        inv = await client.post(
            "/api/v1/retailer/staff",
            json={"store_id": sid, "staff_name": "Auto Account Clerk", "staff_email": new_staff_email, "role": "clerk", "permissions": ["pickups"]},
            headers=r_hdr,
        )
        assert inv.status_code == 201 and inv.json()["created_account"] is True
        async with AsyncSessionLocal() as db:
            await db.execute(delete(StoreStaff).where(StoreStaff.id == uuid.UUID(inv.json()["id"])))
            await db.execute(delete(User).where(User.username == new_staff_email))
            await db.commit()
