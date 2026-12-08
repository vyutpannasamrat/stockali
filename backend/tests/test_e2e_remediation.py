"""End-to-end regression tests for retailer store scoping, product publishing, pickup lifecycle, replenishment, and personalization."""
from __future__ import annotations

import uuid
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete, select

from app.core.database import AsyncSessionLocal
from app.core.security import create_access_token
from app.main import app
from app.models import Product, Store, StoreProduct, User
from app.models.platform_v3 import (
    PickupRequest,
    PickupRequestItem,
    PriceHistory,
    PriceRecord,
    ShoppingList,
    ShoppingListItem,
    StockMovement,
)


@pytest.mark.asyncio
async def test_e2e_retailer_product_publish_customer_pickup_and_replenishment():
    async with AsyncSessionLocal() as db:
        ret_user = (
            await db.execute(select(User).where(User.username == "team_retailer_1"))
        ).scalar_one_or_none()
        cust_user = (
            await db.execute(select(User).where(User.username == "team_customer_1"))
        ).scalar_one_or_none()
        if not ret_user or not cust_user:
            pytest.skip("7-member team accounts not provisioned in this DB")

        other_store = (
            await db.execute(select(Store).where(Store.owner_id != ret_user.id).limit(1))
        ).scalar_one()

    ret_hdr = {"Authorization": f"Bearer {create_access_token({'sub': ret_user.username, 'role': ret_user.role})}"}
    cust_hdr = {"Authorization": f"Bearer {create_access_token({'sub': cust_user.username, 'role': cust_user.role})}"}

    product_id: str | None = None
    list_id: str | None = None
    pickup_id: str | None = None
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            # 1. Retailer sees only owned stores via /api/v1/retailer/stores
            st_res = await client.get("/api/v1/retailer/stores", headers=ret_hdr)
            assert st_res.status_code == 200
            owned_stores = st_res.json()
            assert len(owned_stores) >= 1
            store_id = owned_stores[0]["id"]
            assert all(s["id"] != str(other_store.id) for s in owned_stores)

            # 2. Retailer cannot read unowned store inventory
            forb = await client.get(f"/api/v1/inventory/{other_store.id}", headers=ret_hdr)
            assert forb.status_code == 403

            # 3. Create a new product, link to store, set price & publish
            sku = f"E2E-{uuid.uuid4().hex[:8].upper()}"
            prod_res = await client.post(
                "/api/v1/products",
                json={
                    "sku": sku,
                    "name": f"E2E Test Basmati {sku}",
                    "category": "Groceries",
                    "unit_price": 145.0,
                    "unit_cost": 105.0,
                    "demand_pattern": "regular",
                },
                headers=ret_hdr,
            )
            assert prod_res.status_code == 201
            product_id = prod_res.json()["id"]

            link_res = await client.post(
                "/api/v1/retailer/catalog/link",
                json={"store_id": store_id, "product_id": product_id, "current_stock": 20, "reorder_point": 5},
                headers=ret_hdr,
            )
            assert link_res.status_code == 201

            price_res = await client.post(
                "/api/v1/retailer/prices/bulk",
                json={
                    "store_id": store_id,
                    "items": [
                        {
                            "product_id": product_id,
                            "selling_price": 145.0,
                            "purchase_cost": 105.0,
                            "min_acceptable_price": 110.0,
                            "discount_pct": 0.0,
                            "is_published": True,
                        }
                    ],
                },
                headers=ret_hdr,
            )
            assert price_res.status_code == 200

            # 4. Customer finds published product in catalog and detail view
            cat_res = await client.get(f"/api/v1/products?q={sku}")
            assert cat_res.status_code == 200
            assert any(p["id"] == product_id for p in cat_res.json())

            det_res = await client.get(f"/api/v1/products/{product_id}")
            assert det_res.status_code == 200
            listings = det_res.json().get("availability", [])
            assert any(l["store_id"] == store_id and l["current_stock"] == 20 for l in listings)

            # 5. Customer updates personalization (radius + saved location)
            prof_res = await client.put(
                "/api/v1/customer/profile",
                json={
                    "search_radius_km": 12,
                    "saved_locations": [{"label": "Home", "address": "Viman Nagar, Pune"}],
                },
                headers=cust_hdr,
            )
            assert prof_res.status_code == 200

            # 6. Customer creates shopping list and submits pickup request
            sl_res = await client.post(
                "/api/v1/customer/shopping-lists",
                json={
                    "store_id": store_id,
                    "title": "E2E Pickup",
                    "items": [{"product_id": product_id, "quantity": 2}],
                },
                headers=cust_hdr,
            )
            assert sl_res.status_code == 201
            list_id = sl_res.json()["id"]

            sub_res = await client.post(f"/api/v1/customer/shopping-lists/{list_id}/submit", headers=cust_hdr)
            assert sub_res.status_code == 201
            pickup_id = sub_res.json()["pickup_request_id"]

            # 7. Retailer accepts -> ready -> collected and stock decrements 20 -> 18
            for next_status in ("accepted", "ready", "collected"):
                st_upd = await client.post(
                    f"/api/v1/retailer/pickups/{pickup_id}/status",
                    json={"status": next_status},
                    headers=ret_hdr,
                )
                assert st_upd.status_code == 200

            inv_res = await client.get(f"/api/v1/inventory/{store_id}?q={sku}", headers=ret_hdr)
            assert inv_res.status_code == 200
            assert inv_res.json()[0]["current_stock"] == 18

            # 8. Replenishment recommendations exist for retailer's store
            rep_res = await client.get(f"/api/v1/analytics/replenishment?store_id={store_id}", headers=ret_hdr)
            assert rep_res.status_code == 200
            assert len(rep_res.json()) >= 1
    finally:
        # Clean up temporary E2E records so GraphX product count remains exact
        async with AsyncSessionLocal() as db:
            if pickup_id:
                pk_uuid = uuid.UUID(pickup_id)
                await db.execute(delete(PickupRequestItem).where(PickupRequestItem.pickup_request_id == pk_uuid))
                await db.execute(delete(PickupRequest).where(PickupRequest.id == pk_uuid))
            if list_id:
                sl_uuid = uuid.UUID(list_id)
                await db.execute(delete(ShoppingListItem).where(ShoppingListItem.shopping_list_id == sl_uuid))
                await db.execute(delete(ShoppingList).where(ShoppingList.id == sl_uuid))
            if product_id:
                p_uuid = uuid.UUID(product_id)
                await db.execute(delete(StockMovement).where(StockMovement.product_id == p_uuid))
                await db.execute(delete(PriceHistory).where(PriceHistory.product_id == p_uuid))
                await db.execute(delete(PriceRecord).where(PriceRecord.product_id == p_uuid))
                await db.execute(delete(StoreProduct).where(StoreProduct.product_id == p_uuid))
                await db.execute(delete(Product).where(Product.id == p_uuid))
            await db.commit()
