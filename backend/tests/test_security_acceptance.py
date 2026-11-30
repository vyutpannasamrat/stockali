"""Security Acceptance Tests (Section G): Isolation, RBAC, State Transitions, Deduplication, Privacy, Audit, Secrets & Input Validation."""
import asyncio
import uuid

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.mark.asyncio
async def test_security_protected_endpoints_and_rbac():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Unauthenticated requests must be rejected (401)
        for path in [
            "/api/v1/customer/profile",
            "/api/v1/customer/pickups",
            "/api/v1/retailer/batches",
            "/api/v1/retailer/staff",
            "/api/v1/admin/verifications",
            "/api/v1/admin/audit-logs",
        ]:
            resp = await client.get(path)
            assert resp.status_code == 401, f"Expected 401 for unauthenticated {path}, got {resp.status_code}"

        # Customer token cannot access retailer or admin endpoints (403)
        c_login = await client.post("/api/v1/auth/login", data={"username": "customer1", "password": "stockali123"})
        assert c_login.status_code == 200
        c_hdr = {"Authorization": f"Bearer {c_login.json()['access_token']}"}

        for path in [
            "/api/v1/retailer/batches",
            "/api/v1/retailer/staff",
            "/api/v1/retailer/performance",
            "/api/v1/admin/verifications",
            "/api/v1/admin/audit-logs",
        ]:
            assert (await client.get(path, headers=c_hdr)).status_code == 403

        # Retailer token cannot access admin endpoints (403)
        r_login = await client.post("/api/v1/auth/login", data={"username": "retailer1", "password": "stockali123"})
        assert r_login.status_code == 200
        r_hdr = {"Authorization": f"Bearer {r_login.json()['access_token']}"}
        assert (await client.get("/api/v1/admin/verifications", headers=r_hdr)).status_code == 403
        assert (await client.get("/api/v1/admin/audit-logs", headers=r_hdr)).status_code == 403


@pytest.mark.asyncio
async def test_security_cross_customer_isolation_dedup_and_pickup_transitions():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Login customer1
        c1_login = await client.post("/api/v1/auth/login", data={"username": "customer1", "password": "stockali123"})
        c1_hdr = {"Authorization": f"Bearer {c1_login.json()['access_token']}"}

        # Register/login isolated customer2
        c2_name = f"sec_cust_{uuid.uuid4().hex[:8]}"
        await client.post(
            "/api/v1/auth/register",
            json={"username": c2_name, "password": "StrongPassword123!", "role": "customer"},
        )
        c2_login = await client.post("/api/v1/auth/login", data={"username": c2_name, "password": "StrongPassword123!"})
        assert c2_login.status_code == 200
        c2_hdr = {"Authorization": f"Bearer {c2_login.json()['access_token']}"}

        # Get store + product
        prods = (await client.get("/api/v1/products", params={"limit": 1})).json()
        pid = prods[0]["id"]
        cmp_data = (await client.get("/api/v1/products/compare", params={"product_id": pid})).json()
        sid = cmp_data["items"][0]["store_id"]

        # Customer1 creates a shopping list
        r_sl = await client.post(
            "/api/v1/customer/shopping-lists",
            json={"store_id": sid, "title": "Security Test List", "items": [{"product_id": pid, "quantity": 1}]},
            headers=c1_hdr,
        )
        assert r_sl.status_code == 201
        sl_id = r_sl.json()["id"]

        # Cross-customer isolation: customer2 cannot submit customer1's shopping list
        r_c2_sub = await client.post(f"/api/v1/customer/shopping-lists/{sl_id}/submit", headers=c2_hdr)
        assert r_c2_sub.status_code == 404

        # Customer1 submits once -> 201
        r_sub1 = await client.post(f"/api/v1/customer/shopping-lists/{sl_id}/submit", headers=c1_hdr)
        assert r_sub1.status_code == 201
        pk_id = r_sub1.json()["pickup_request_id"]

        # Duplicate reservation prevention: submitting the same list again -> 409
        r_sub2 = await client.post(f"/api/v1/customer/shopping-lists/{sl_id}/submit", headers=c1_hdr)
        assert r_sub2.status_code == 409

        # Cross-customer isolation: customer2 sees 0 pickups belonging to customer1
        c2_pickups = (await client.get("/api/v1/customer/pickups", headers=c2_hdr)).json()
        assert all(p["id"] != pk_id for p in c2_pickups)

        # Pickup state-transition validation: submitted -> ready -> collected (valid), collected -> packing (invalid 400)
        r_login = await client.post("/api/v1/auth/login", data={"username": "retailer1", "password": "stockali123"})
        r_hdr = {"Authorization": f"Bearer {r_login.json()['access_token']}"}
        assert (
            await client.post(f"/api/v1/retailer/pickups/{pk_id}/status", json={"status": "ready"}, headers=r_hdr)
        ).status_code == 200
        assert (
            await client.post(f"/api/v1/retailer/pickups/{pk_id}/status", json={"status": "collected"}, headers=r_hdr)
        ).status_code == 200
        bad_trans = await client.post(f"/api/v1/retailer/pickups/{pk_id}/status", json={"status": "packing"}, headers=r_hdr)
        assert bad_trans.status_code == 400


@pytest.mark.asyncio
async def test_security_privacy_audit_secrets_and_csv_validation():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r_login = await client.post("/api/v1/auth/login", data={"username": "retailer1", "password": "stockali123"})
        r_hdr = {"Authorization": f"Bearer {r_login.json()['access_token']}"}

        # Input validation on CSV import: empty, missing sku header, negative price
        assert (await client.post("/api/v1/retailer/catalog/import-csv", json={"csv_text": "   "}, headers=r_hdr)).status_code == 400
        assert (
            await client.post("/api/v1/retailer/catalog/import-csv", json={"csv_text": "name,price\nMilk,50"}, headers=r_hdr)
        ).status_code == 400
        assert (
            await client.post(
                "/api/v1/retailer/catalog/import-csv",
                json={"csv_text": "sku,name,unit_price,unit_cost\nBAD-SKU,Bad Item,-10,5"},
                headers=r_hdr,
            )
        ).status_code == 400

        # Secret handling & privacy: public/profile/observability responses must never expose hashed_password or secrets
        c_login = await client.post("/api/v1/auth/login", data={"username": "customer1", "password": "stockali123"})
        c_hdr = {"Authorization": f"Bearer {c_login.json()['access_token']}"}
        prof_text = (await client.get("/api/v1/customer/profile", headers=c_hdr)).text
        obs_text = (await client.get("/api/v1/observability/status")).text
        trends_text = (await client.get("/api/v1/customer/trends")).text
        for body_text in (prof_text, obs_text, trends_text):
            assert "hashed_password" not in body_text
            assert "stockali123" not in body_text

        # Admin audit logging: admin action records an audit log entry
        a_login = await client.post("/api/v1/auth/login", data={"username": "admin1", "password": "stockali123"})
        a_hdr = {"Authorization": f"Bearer {a_login.json()['access_token']}"}
        verifs = (await client.get("/api/v1/admin/verifications", headers=a_hdr)).json()
        sid = verifs[0]["store_id"]
        note = f"Audit test {uuid.uuid4().hex[:6]}"
        rev = await client.post(
            f"/api/v1/admin/verifications/{sid}/review",
            json={"decision": "verified", "note": note},
            headers=a_hdr,
        )
        assert rev.status_code == 200
        logs = (await client.get("/api/v1/admin/audit-logs", headers=a_hdr)).json()
        assert any(note in str(log) for log in logs)


@pytest.mark.asyncio
async def test_security_concurrent_inventory_reservation_and_duplicate_submit():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        c_login = await client.post("/api/v1/auth/login", data={"username": "customer1", "password": "stockali123"})
        c_hdr = {"Authorization": f"Bearer {c_login.json()['access_token']}"}
        r_login = await client.post("/api/v1/auth/login", data={"username": "retailer1", "password": "stockali123"})
        r_hdr = {"Authorization": f"Bearer {r_login.json()['access_token']}"}

        prods = (await client.get("/api/v1/products", params={"limit": 1})).json()
        pid = prods[0]["id"]
        cmp_data = (await client.get("/api/v1/products/compare", params={"product_id": pid})).json()
        item = cmp_data["items"][0]
        sid = item["store_id"]

        # 1. Concurrent duplicate shopping-list submit: 5 parallel requests -> exactly 1 succeeds (201), 4 rejected (409)
        r_sl = await client.post(
            "/api/v1/customer/shopping-lists",
            json={"store_id": sid, "title": "Concurrent Submit Test", "items": [{"product_id": pid, "quantity": 1}]},
            headers=c_hdr,
        )
        assert r_sl.status_code == 201
        sl_id = r_sl.json()["id"]

        sub_resps = await asyncio.gather(
            *[client.post(f"/api/v1/customer/shopping-lists/{sl_id}/submit", headers=c_hdr) for _ in range(5)]
        )
        codes = [r.status_code for r in sub_resps]
        assert codes.count(201) == 1, f"Expected exactly 1 concurrent 201, got {codes}"
        assert codes.count(409) == 4, f"Expected 4 concurrent 409s, got {codes}"

        # 2. Invalid/negative inventory adjustments rejected
        bad_recv = await client.post(
            "/api/v1/retailer/movements",
            json={"store_id": sid, "product_id": pid, "movement_type": "received", "quantity_delta": -5, "reason": "bad"},
            headers=r_hdr,
        )
        assert bad_recv.status_code == 400

        over_res = await client.post(
            "/api/v1/retailer/movements",
            json={"store_id": sid, "product_id": pid, "movement_type": "reserved", "quantity_delta": 999999, "reason": "oversell"},
            headers=r_hdr,
        )
        assert over_res.status_code == 409

        # 3. Concurrent stock reservation race condition test: ensure 2 parallel reservations for full stock never both succeed
        # First add 5 units so stock >= 5, read exact stock via store profile, then race 2 reservations of full stock
        add_r = await client.post(
            "/api/v1/retailer/movements",
            json={"store_id": sid, "product_id": pid, "movement_type": "received", "quantity_delta": 5, "reason": "race test prep"},
            headers=r_hdr,
        )
        assert add_r.status_code == 201
        avail = add_r.json()["new_stock"]

        race_resps = await asyncio.gather(
            client.post(
                "/api/v1/retailer/movements",
                json={"store_id": sid, "product_id": pid, "movement_type": "reserved", "quantity_delta": avail, "reason": "race 1"},
                headers=r_hdr,
            ),
            client.post(
                "/api/v1/retailer/movements",
                json={"store_id": sid, "product_id": pid, "movement_type": "reserved", "quantity_delta": avail, "reason": "race 2"},
                headers=r_hdr,
            ),
        )
        race_codes = [r.status_code for r in race_resps]
        assert race_codes.count(201) == 1, f"Race condition! Expected 1 reservation to succeed, got {race_codes}"
        assert race_codes.count(409) == 1, f"Expected 1 reservation to fail with 409, got {race_codes}"

        # Restore stock so downstream tests remain unaffected
        await client.post(
            "/api/v1/retailer/movements",
            json={"store_id": sid, "product_id": pid, "movement_type": "received", "quantity_delta": avail - 5, "reason": "race test cleanup"},
            headers=r_hdr,
        )
