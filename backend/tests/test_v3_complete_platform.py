"""Comprehensive V3 Platform Tests: B2C, B2B, Admin, Data Science & RBAC."""
import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.mark.asyncio
async def test_b2c_search_compare_shopping_list_pickup_and_profile():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # 1. Read-only search by brand, barcode, typo-tolerance, autocomplete, popular searches
        r_brand = await client.get("/api/v1/products", params={"q": "Sourdough"})
        assert r_brand.status_code == 200 and len(r_brand.json()) >= 1

        r_typo = await client.get("/api/v1/products", params={"q": "Sourdogh"})
        assert r_typo.status_code == 200 and len(r_typo.json()) >= 1

        r_auto = await client.get("/api/v1/products/autocomplete", params={"q": "Milk"})
        assert r_auto.status_code == 200 and len(r_auto.json()) >= 1

        r_pop = await client.get("/api/v1/products/popular-searches")
        assert r_pop.status_code == 200

        pid = r_auto.json()[0]["id"]
        r_cmp = await client.get("/api/v1/products/compare", params={"product_id": pid})
        assert r_cmp.status_code == 200
        assert r_cmp.json()["comparison_coverage_count"] >= 1

        # 2. Customer auth + profile + demo verification
        c_login = await client.post("/api/v1/auth/login", data={"username": "customer1", "password": "stockali123"})
        assert c_login.status_code == 200
        c_hdr = {"Authorization": f"Bearer {c_login.json()['access_token']}"}

        r_prof = await client.get("/api/v1/customer/profile", headers=c_hdr)
        assert r_prof.status_code == 200
        assert r_prof.json()["username"] == "customer1"

        r_ver = await client.post(
            "/api/v1/customer/verify-contact",
            json={"channel": "email", "target": "customer1@stockali.demo", "demo_otp": "123456"},
            headers=c_hdr,
        )
        assert r_ver.status_code == 200 and r_ver.json()["mode"] == "DEMONSTRATION"

        # 3. Store profile, trends, highlights
        sid = r_cmp.json()["items"][0]["store_id"]
        r_sp = await client.get(f"/api/v1/customer/stores/{sid}/profile")
        assert r_sp.status_code == 200 and r_sp.json()["store"]["verification_status"] == "verified"

        assert (await client.get("/api/v1/customer/trends")).status_code == 200
        assert (await client.get("/api/v1/customer/highlights")).status_code == 200

        # 4. Create & submit shopping list -> creates pickup request (pay at store)
        r_sl = await client.post(
            "/api/v1/customer/shopping-lists",
            json={"store_id": sid, "title": "Pytest Pickup", "items": [{"product_id": pid, "quantity": 1}]},
            headers=c_hdr,
        )
        assert r_sl.status_code == 201
        sl_id = r_sl.json()["id"]

        r_sub = await client.post(f"/api/v1/customer/shopping-lists/{sl_id}/submit", headers=c_hdr)
        assert r_sub.status_code == 201
        assert r_sub.json()["payment_mode"] == "pay_at_store"
        pk_id = r_sub.json()["pickup_request_id"]

        # 5. Customer cannot access retailer or admin endpoints
        assert (await client.get("/api/v1/retailer/batches", headers=c_hdr)).status_code == 403
        assert (await client.get("/api/v1/admin/verifications", headers=c_hdr)).status_code == 403

        # 6. Retailer accepts & marks ready, then customer views notifications
        r_login = await client.post("/api/v1/auth/login", data={"username": "retailer1", "password": "stockali123"})
        r_hdr = {"Authorization": f"Bearer {r_login.json()['access_token']}"}
        assert (
            await client.post(f"/api/v1/retailer/pickups/{pk_id}/status", json={"status": "ready"}, headers=r_hdr)
        ).status_code == 200
        notifs = (await client.get("/api/v1/customer/notifications", headers=c_hdr)).json()
        assert len(notifs) >= 1


@pytest.mark.asyncio
async def test_b2b_retailer_ds_and_admin_workflows():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r_login = await client.post("/api/v1/auth/login", data={"username": "retailer1", "password": "stockali123"})
        r_hdr = {"Authorization": f"Bearer {r_login.json()['access_token']}"}

        # Retailer endpoints
        assert (await client.get("/api/v1/retailer/verification", headers=r_hdr)).status_code == 200
        assert (await client.get("/api/v1/retailer/staff", headers=r_hdr)).status_code == 200
        assert (await client.get("/api/v1/retailer/batches", headers=r_hdr)).status_code == 200
        assert (await client.get("/api/v1/retailer/movements", headers=r_hdr)).status_code == 200
        assert (await client.get("/api/v1/retailer/prices", headers=r_hdr)).status_code == 200
        assert (await client.get("/api/v1/retailer/restock-categories", headers=r_hdr)).status_code == 200
        assert (await client.get("/api/v1/retailer/restock-records", headers=r_hdr)).status_code == 200
        assert (await client.get("/api/v1/retailer/discounts", headers=r_hdr)).status_code == 200
        assert (await client.get("/api/v1/retailer/highlights", headers=r_hdr)).status_code == 200
        assert (await client.get("/api/v1/retailer/performance", headers=r_hdr)).status_code == 200
        assert (await client.get("/api/v1/retailer/catalog/export-csv", headers=r_hdr)).status_code == 200

        # Data Science endpoints
        r_abc = await client.get("/api/v1/ds/abc-xyz", headers=r_hdr)
        assert r_abc.status_code == 200 and len(r_abc.json()["items"]) >= 1
        assert (await client.get("/api/v1/ds/inventory-health", headers=r_hdr)).status_code == 200
        assert (await client.get("/api/v1/ds/anomalies", headers=r_hdr)).status_code == 200

        # Retailer blocked from Admin
        assert (await client.get("/api/v1/admin/verifications", headers=r_hdr)).status_code == 403

        # Admin endpoints
        a_login = await client.post("/api/v1/auth/login", data={"username": "admin1", "password": "stockali123"})
        a_hdr = {"Authorization": f"Bearer {a_login.json()['access_token']}"}
        assert (await client.get("/api/v1/admin/verifications", headers=a_hdr)).status_code == 200
        assert (await client.get("/api/v1/admin/stale-inventory", headers=a_hdr)).status_code == 200
        assert (await client.get("/api/v1/admin/duplicates", headers=a_hdr)).status_code == 200
        assert (await client.get("/api/v1/admin/support-requests", headers=a_hdr)).status_code == 200
        assert (await client.get("/api/v1/admin/settings", headers=a_hdr)).status_code == 200
        assert (await client.get("/api/v1/admin/audit-logs", headers=a_hdr)).status_code == 200
