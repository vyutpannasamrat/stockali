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
        # Public admin self-registration must be rejected
        r_admin_reg = await client.post(
            "/api/v1/auth/register",
            json={"username": f"bad_admin_{uuid.uuid4().hex[:6]}", "password": "StrongPassword123!", "role": "admin"},
        )
        assert r_admin_reg.status_code == 403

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

        # Get retailer1's store + stocked product
        prods = (await client.get("/api/v1/products", params={"q": "GRO-001", "limit": 1})).json()
        pid = prods[0]["id"]
        sid = (await client.get("/api/v1/stores", params={"region": "East"})).json()[0]["id"]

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

        prods = (await client.get("/api/v1/products", params={"q": "GRO-001", "limit": 1})).json()
        pid = prods[0]["id"]
        sid = (await client.get("/api/v1/stores", params={"region": "East"})).json()[0]["id"]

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
        from sqlalchemy import select as _select
        from app.core.database import AsyncSessionLocal as _AsyncSessionLocal
        async with _AsyncSessionLocal() as db_chk:
            from app.models import StoreProduct as _SP
            _sp = (await db_chk.execute(_select(_SP).where(_SP.store_id == uuid.UUID(sid), _SP.product_id == uuid.UUID(pid)))).scalar_one()
            avail = _sp.current_stock - _sp.reserved_stock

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


@pytest.mark.asyncio
async def test_security_phase1_multitenant_staff_reservations_and_suspended_stores():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Setup retailer1 & retailer2
        r1_login = await client.post("/api/v1/auth/login", data={"username": "retailer1", "password": "stockali123"})
        r1_hdr = {"Authorization": f"Bearer {r1_login.json()['access_token']}"}

        r2_name = f"sec_ret_{uuid.uuid4().hex[:8]}"
        r2_reg = await client.post("/api/v1/auth/register", json={"username": r2_name, "password": "StrongPassword123!", "role": "retailer"})
        assert r2_reg.status_code == 201
        assert r2_reg.json()["role"] == "customer"
        assert r2_reg.json()["retailer_status"] == "pending"
        r2_id = r2_reg.json()["id"]

        r2_login = await client.post("/api/v1/auth/login", data={"username": r2_name, "password": "StrongPassword123!"})
        r2_hdr_pending = {"Authorization": f"Bearer {r2_login.json()['access_token']}"}
        # Pending retailer cannot create a store before admin approval
        assert (
            await client.post(
                "/api/v1/retailer/stores",
                json={"name": f"Blocked Store {r2_name}", "region": "South", "address": "100 Test Road"},
                headers=r2_hdr_pending,
            )
        ).status_code == 403

        a_login = await client.post("/api/v1/auth/login", data={"username": "admin1", "password": "stockali123"})
        a_hdr = {"Authorization": f"Bearer {a_login.json()['access_token']}"}
        assert (
            await client.post(
                f"/api/v1/admin/retailers/{r2_id}/review",
                json={"decision": "approved", "note": "Verified in security test"},
                headers=a_hdr,
            )
        ).status_code == 200

        r2_login = await client.post("/api/v1/auth/login", data={"username": r2_name, "password": "StrongPassword123!"})
        r2_hdr = {"Authorization": f"Bearer {r2_login.json()['access_token']}"}

        # Approved Retailer2 creates their own store
        st2_resp = await client.post(
            "/api/v1/retailer/stores",
            json={"name": f"Isolated Store {r2_name}", "region": "South", "address": "100 Test Road"},
            headers=r2_hdr,
        )
        assert st2_resp.status_code == 201
        sid2 = st2_resp.json()["id"]
        staff_name: str | None = None
        try:
            # Retailer1's store
            r1_verifs = (await client.get("/api/v1/retailer/verification", headers=r1_hdr)).json()
            sid1 = r1_verifs[0]["store_id"]
            prods = (await client.get("/api/v1/products", params={"q": "GRO-001", "limit": 1})).json()
            pid = prods[0]["id"]

            # Cross-retailer isolation: retailer2 sees only sid2 in /verification and gets 403 on sid1 mutations
            r2_verifs = (await client.get("/api/v1/retailer/verification", headers=r2_hdr)).json()
            assert all(v["store_id"] == sid2 for v in r2_verifs)
            assert (
                await client.post(
                    "/api/v1/retailer/movements",
                    json={"store_id": sid1, "product_id": pid, "movement_type": "received", "quantity_delta": 1, "reason": "cross"},
                    headers=r2_hdr,
                )
            ).status_code == 403
            assert (
                await client.put(
                    f"/api/v1/retailer/prices/{sid1}/{pid}",
                    json={"selling_price": 99.0, "purchase_cost": 50.0, "min_acceptable_price": 60.0},
                    headers=r2_hdr,
                )
            ).status_code == 403

            # Staff permission enforcement: register user as customer, invite to sid2 with only ["pickups"] permission
            staff_name = f"sec_staff_{uuid.uuid4().hex[:8]}"
            reg_s = await client.post("/api/v1/auth/register", json={"username": staff_name, "password": "StrongPassword123!", "role": "customer"})
            assert reg_s.status_code == 201
            inv = await client.post(
                "/api/v1/retailer/staff",
                json={"store_id": sid2, "staff_name": "Pickup Clerk", "staff_email": staff_name, "role": "clerk", "permissions": ["pickups"]},
                headers=r2_hdr,
            )
            assert inv.status_code == 201
            s_login = await client.post("/api/v1/auth/login", data={"username": staff_name, "password": "StrongPassword123!"})
            s_hdr = {"Authorization": f"Bearer {s_login.json()['access_token']}"}

            # Staff CAN list pickups (200) but CANNOT edit pricing (403) or inventory movements (403)
            assert (await client.get("/api/v1/retailer/pickups", headers=s_hdr)).status_code == 200
            assert (
                await client.put(
                    f"/api/v1/retailer/prices/{sid2}/{pid}",
                    json={"selling_price": 99.0, "purchase_cost": 50.0, "min_acceptable_price": 60.0},
                    headers=s_hdr,
                )
            ).status_code == 403
            assert (
                await client.post(
                    "/api/v1/retailer/movements",
                    json={"store_id": sid2, "product_id": pid, "movement_type": "received", "quantity_delta": 1, "reason": "no perm"},
                    headers=s_hdr,
                )
            ).status_code == 403

            # Atomic pickup reservation, no double reserve, and release on cancel
            # Ensure sufficient available stock at sid1 for GRO-001 regardless of prior runs
            await client.post(
                "/api/v1/retailer/movements",
                json={"store_id": sid1, "product_id": pid, "movement_type": "received", "quantity_delta": 10, "reason": "security test stock buffer"},
                headers=r1_hdr,
            )
            c_login = await client.post("/api/v1/auth/login", data={"username": "customer1", "password": "stockali123"})
            c_hdr = {"Authorization": f"Bearer {c_login.json()['access_token']}"}
            sl_r = await client.post(
                "/api/v1/customer/shopping-lists",
                json={"store_id": sid1, "title": "Reserve Flow", "items": [{"product_id": pid, "quantity": 2}]},
                headers=c_hdr,
            )
            assert sl_r.status_code == 201
            pk_r = await client.post(f"/api/v1/customer/shopping-lists/{sl_r.json()['id']}/submit", headers=c_hdr)
            pk_id = pk_r.json()["pickup_request_id"]

            # Accept -> reserves 2; Packing -> does NOT double reserve; Cancel -> releases 2
            assert (await client.post(f"/api/v1/retailer/pickups/{pk_id}/status", json={"status": "accepted"}, headers=r1_hdr)).status_code == 200
            assert (await client.post(f"/api/v1/retailer/pickups/{pk_id}/status", json={"status": "packing"}, headers=r1_hdr)).status_code == 200
            # Retailer2 cannot transition Retailer1's pickup
            assert (await client.post(f"/api/v1/retailer/pickups/{pk_id}/status", json={"status": "ready"}, headers=r2_hdr)).status_code == 403
            assert (await client.post(f"/api/v1/retailer/pickups/{pk_id}/status", json={"status": "cancelled"}, headers=r1_hdr)).status_code == 200

            # Suspended store filtering: admin suspends sid2 -> hidden from /stores and blocked from shopping list creation
            a_login = await client.post("/api/v1/auth/login", data={"username": "admin1", "password": "stockali123"})
            a_hdr = {"Authorization": f"Bearer {a_login.json()['access_token']}"}
            assert (
                await client.post(
                    f"/api/v1/admin/verifications/{sid2}/review",
                    json={"decision": "suspended", "note": "Audit suspension test"},
                    headers=a_hdr,
                )
            ).status_code == 200
            stores_pub = (await client.get("/api/v1/stores", params={"region": "South", "limit": 500})).json()
            assert all(s["id"] != sid2 for s in stores_pub)
            assert (
                await client.post(
                    "/api/v1/customer/shopping-lists",
                    json={"store_id": sid2, "title": "Suspended Test", "items": [{"product_id": pid, "quantity": 1}]},
                    headers=c_hdr,
                )
            ).status_code == 403

            # Inactive staff enforcement + concurrent accept/collect idempotency + cleanup
            from sqlalchemy import delete, select, update
            from app.core.database import AsyncSessionLocal
            from app.models import Store, StoreProduct, User
            from app.models.platform_v3 import StoreStaff

            async with AsyncSessionLocal() as db:
                await db.execute(
                    update(StoreStaff).where(StoreStaff.store_id == uuid.UUID(sid2)).values(status="inactive")
                )
                await db.commit()
            assert (await client.get("/api/v1/retailer/pickups", headers=s_hdr)).json() == []

            # Concurrent accept & concurrent collect on in-stock item at sid1
            in_sid = sid1
            async with AsyncSessionLocal() as db:
                sp_before = (
                    await db.execute(
                        select(StoreProduct).where(
                            StoreProduct.store_id == uuid.UUID(in_sid), StoreProduct.product_id == uuid.UUID(pid)
                        )
                    )
                ).scalar_one()
                stock_before, res_before = sp_before.current_stock, sp_before.reserved_stock

            sl2 = await client.post(
                "/api/v1/customer/shopping-lists",
                json={"store_id": in_sid, "title": "Concurrent Collect Test", "items": [{"product_id": pid, "quantity": 1}]},
                headers=c_hdr,
            )
            assert sl2.status_code == 201
            pk2_id = (await client.post(f"/api/v1/customer/shopping-lists/{sl2.json()['id']}/submit", headers=c_hdr)).json()["pickup_request_id"]

            acc_resps = await asyncio.gather(
                client.post(f"/api/v1/retailer/pickups/{pk2_id}/status", json={"status": "accepted"}, headers=r1_hdr),
                client.post(f"/api/v1/retailer/pickups/{pk2_id}/status", json={"status": "accepted"}, headers=r1_hdr),
            )
            assert all(r.status_code == 200 for r in acc_resps)
            async with AsyncSessionLocal() as db:
                sp_mid = (
                    await db.execute(
                        select(StoreProduct).where(
                            StoreProduct.store_id == uuid.UUID(in_sid), StoreProduct.product_id == uuid.UUID(pid)
                        )
                    )
                ).scalar_one()
                assert sp_mid.reserved_stock == res_before + 1
                assert sp_mid.current_stock == stock_before

            assert (await client.post(f"/api/v1/retailer/pickups/{pk2_id}/status", json={"status": "ready"}, headers=r1_hdr)).status_code == 200
            col_resps = await asyncio.gather(
                client.post(f"/api/v1/retailer/pickups/{pk2_id}/status", json={"status": "collected"}, headers=r1_hdr),
                client.post(f"/api/v1/retailer/pickups/{pk2_id}/status", json={"status": "collected"}, headers=r1_hdr),
            )
            assert all(r.status_code == 200 for r in col_resps)
            async with AsyncSessionLocal() as db:
                sp_after = (
                    await db.execute(
                        select(StoreProduct).where(
                            StoreProduct.store_id == uuid.UUID(in_sid), StoreProduct.product_id == uuid.UUID(pid)
                        )
                    )
                ).scalar_one()
                assert sp_after.current_stock == stock_before - 1
                assert sp_after.reserved_stock == res_before
        finally:
            # Cleanup temporary test store and users so GraphX store count remains exact
            from sqlalchemy import delete as sql_delete
            from app.models import Store, User
            from app.models.platform_v3 import StoreStaff, StoreVerification

            async with AsyncSessionLocal() as db:
                await db.execute(sql_delete(StoreStaff).where(StoreStaff.store_id == uuid.UUID(sid2)))
                await db.execute(sql_delete(StoreVerification).where(StoreVerification.store_id == uuid.UUID(sid2)))
                await db.execute(sql_delete(Store).where(Store.id == uuid.UUID(sid2)))
                usernames = [u for u in (r2_name, staff_name) if u]
                if usernames:
                    await db.execute(sql_delete(User).where(User.username.in_(usernames)))
                await db.commit()
