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

        r_login = await client.post("/api/v1/auth/login", data={"username": "retailer1", "password": "stockali123"})
        r_hdr = {"Authorization": f"Bearer {r_login.json()['access_token']}"}
        r_batches = (await client.get("/api/v1/retailer/batches", headers=r_hdr)).json()
        retailer_store_ids = {b["store_id"] for b in r_batches}

        pid = r_auto.json()[0]["id"]
        r_cmp = await client.get("/api/v1/products/compare", params={"product_id": pid, "in_stock_only": True})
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

        # 3. Store profile, trends, highlights (pick a store owned by retailer1 if available in compare, else from retailer1 batches)
        matched_cmp = next((it for it in r_cmp.json()["items"] if it["store_id"] in retailer_store_ids), None)
        if matched_cmp:
            sid = matched_cmp["store_id"]
        else:
            sid = r_batches[0]["store_id"]
            pid = r_batches[0]["product_id"]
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


@pytest.mark.asyncio
async def test_phase2_phase3_draft_edit_sub_cancel_restock_notify_and_catalog():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        c_login = await client.post("/api/v1/auth/login", data={"username": "customer1", "password": "stockali123"})
        c_hdr = {"Authorization": f"Bearer {c_login.json()['access_token']}"}
        r_login = await client.post("/api/v1/auth/login", data={"username": "retailer1", "password": "stockali123"})
        r_hdr = {"Authorization": f"Bearer {r_login.json()['access_token']}"}

        r_batches = (await client.get("/api/v1/retailer/batches", headers=r_hdr)).json()
        sid = r_batches[0]["store_id"]
        store_inv = (await client.get(f"/api/v1/inventory/{sid}", headers=r_hdr)).json()
        in_stock_prods = [it["product_id"] for it in store_inv if it["current_stock"] >= 2]
        pid1, pid2 = in_stock_prods[0], in_stock_prods[1]

        # 1. Draft shopping list PATCH & item DELETE (B2C-G-05, B2C-G-06)
        sl = await client.post(
            "/api/v1/customer/shopping-lists",
            json={"store_id": sid, "title": "Draft Edit Test", "items": [{"product_id": pid1, "quantity": 1}, {"product_id": pid2, "quantity": 1}]},
            headers=c_hdr,
        )
        assert sl.status_code == 201
        sl_id = sl.json()["id"]

        patch_r = await client.patch(
            f"/api/v1/customer/shopping-lists/{sl_id}",
            json={"title": "Edited Draft", "items": [{"product_id": pid1, "quantity": 2}, {"product_id": pid2, "quantity": 1}]},
            headers=c_hdr,
        )
        assert patch_r.status_code == 200

        lists_data = (await client.get("/api/v1/customer/shopping-lists", headers=c_hdr)).json()
        edited = next(x for x in lists_data if x["id"] == sl_id)
        assert edited["title"] == "Edited Draft" and len(edited["items"]) == 2
        del_r = await client.delete(
            f"/api/v1/customer/shopping-lists/{sl_id}/items/{edited['items'][1]['id']}",
            headers=c_hdr,
        )
        assert del_r.status_code == 200

        # 2. Submit -> retailer proposes substitution -> customer accepts -> customer cancels (B2C-G-14, B2C-G-15)
        sub = await client.post(f"/api/v1/customer/shopping-lists/{sl_id}/submit", headers=c_hdr)
        assert sub.status_code == 201
        pk_id = sub.json()["pickup_request_id"]

        pickups_r = (await client.get("/api/v1/retailer/pickups", headers=r_hdr)).json()
        pk_obj = next(p for p in pickups_r if p["id"] == pk_id)
        assert "available_stock" in pk_obj["items"][0]
        item_id = pk_obj["items"][0]["id"]

        acc = await client.post(
            f"/api/v1/retailer/pickups/{pk_id}/status",
            json={
                "status": "accepted",
                "item_updates": [{"item_id": item_id, "confirmed_qty": 1, "item_status": "substitution_proposed", "proposed_substitution": "Alt Brand"}],
            },
            headers=r_hdr,
        )
        assert acc.status_code == 200

        sub_resp = await client.post(
            f"/api/v1/customer/pickups/{pk_id}/substitution-response",
            json={"item_id": item_id, "accept": True},
            headers=c_hdr,
        )
        assert sub_resp.status_code == 200 and sub_resp.json()["item_status"] == "substitution_accepted"

        cancel_r = await client.post(f"/api/v1/customer/pickups/{pk_id}/cancel", headers=c_hdr)
        assert cancel_r.status_code == 200 and cancel_r.json()["status"] == "cancelled"

        # 3. Mark notification read (SHR-D-06) & verify substitution_proposed notification (B2C-L-04)
        notifs = (await client.get("/api/v1/customer/notifications", headers=c_hdr)).json()
        assert any(n.get("category") == "substitution_proposed" for n in notifs)
        if notifs:
            mr = await client.post(f"/api/v1/customer/notifications/{notifs[0]['id']}/read", headers=c_hdr)
            assert mr.status_code == 200 and mr.json()["is_read"] is True

        # 4. Price history append-only + listing active toggle (B2B-F-05, B2B-D-15)
        pr_upd = await client.put(
            f"/api/v1/retailer/prices/{sid}/{pid1}",
            json={"selling_price": 120.0, "purchase_cost": 80.0, "min_acceptable_price": 90.0, "discount_pct": 5.0},
            headers=r_hdr,
        )
        assert pr_upd.status_code == 200
        hist = (await client.get(f"/api/v1/retailer/prices/{sid}/{pid1}/history", headers=r_hdr)).json()
        assert len(hist) >= 1 and hist[0]["selling_price"] == 120.0

        tog = await client.patch(
            f"/api/v1/retailer/listings/{sid}/{pid1}/active",
            json={"is_active": True},
            headers=r_hdr,
        )
        assert tog.status_code == 200 and tog.json()["is_active"] is True


@pytest.mark.asyncio
async def test_phase2_b2c_complete_workflows():
    import uuid
    from sqlalchemy import delete
    from app.core.database import AsyncSessionLocal
    from app.models import User

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # 1. Normalized unit price + region-filtered trends + opening_hours in pickups
        prods = (await client.get("/api/v1/products", params={"limit": 3})).json()
        pid = prods[0]["id"]
        cmp_r = await client.get("/api/v1/products/compare", params={"product_id": pid})
        assert cmp_r.status_code == 200
        assert "unit_price_normalized" in cmp_r.json()["items"][0]

        tr_r = await client.get("/api/v1/customer/trends", params={"days": 30, "region": "East"})
        assert tr_r.status_code == 200 and tr_r.json()["region"] == "East"

        # 2. Alternate names search (B2C-B-05)
        alt_r = await client.get("/api/v1/products", params={"q": "A2"})
        assert alt_r.status_code == 200

        # 3. Draft delete + mark-all-read + temp account anonymization
        tmp_user = f"b2c_tmp_{uuid.uuid4().hex[:8]}"
        await client.post("/api/v1/auth/register", json={"username": tmp_user, "password": "StrongPassword123!", "role": "customer"})
        u_login = await client.post("/api/v1/auth/login", data={"username": tmp_user, "password": "StrongPassword123!"})
        u_hdr = {"Authorization": f"Bearer {u_login.json()['access_token']}"}

        sid = cmp_r.json()["items"][0]["store_id"]
        sl = await client.post(
            "/api/v1/customer/shopping-lists",
            json={"store_id": sid, "title": "To Delete", "items": [{"product_id": pid, "quantity": 1}]},
            headers=u_hdr,
        )
        assert sl.status_code == 201
        del_r = await client.delete(f"/api/v1/customer/shopping-lists/{sl.json()['id']}", headers=u_hdr)
        assert del_r.status_code == 200

        read_all = await client.post("/api/v1/customer/notifications/read-all", headers=u_hdr)
        assert read_all.status_code == 200

        anon = await client.delete("/api/v1/customer/account", headers=u_hdr)
        assert anon.status_code == 200 and anon.json()["status"] == "anonymized"

        # Cleanup temp user
        async with AsyncSessionLocal() as db:
            await db.execute(delete(User).where(User.username == tmp_user))
            await db.commit()


@pytest.mark.asyncio
async def test_phase3_retailer_batches_thresholds_trends_and_bulk():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r_login = await client.post("/api/v1/auth/login", data={"username": "retailer1", "password": "stockali123"})
        r_hdr = {"Authorization": f"Bearer {r_login.json()['access_token']}"}

        # 1. Batch edit (B2B-E-05)
        batches = (await client.get("/api/v1/retailer/batches", headers=r_hdr)).json()
        assert len(batches) >= 1
        bid = batches[0]["id"]
        orig_qty = batches[0]["quantity"]
        b_upd = await client.patch(f"/api/v1/retailer/batches/{bid}", json={"quantity": orig_qty + 1}, headers=r_hdr)
        assert b_upd.status_code == 200 and b_upd.json()["quantity"] == orig_qty + 1
        await client.patch(f"/api/v1/retailer/batches/{bid}", json={"quantity": orig_qty}, headers=r_hdr)

        # 2. Thresholds update (B2B-D-10/11/12)
        prods = (await client.get("/api/v1/products", params={"limit": 1})).json()
        sid = batches[0]["store_id"]
        pid = batches[0]["product_id"]
        th = await client.patch(
            f"/api/v1/retailer/thresholds/{sid}/{pid}",
            json={"reorder_point": 12, "safety_stock": 6, "max_stock_level": 200},
            headers=r_hdr,
        )
        assert th.status_code == 200 and th.json()["safety_stock"] == 6 and th.json()["max_stock_level"] == 200

        # 3. Restock trends, performance avg_prep_minutes & dashboard category filter (B2B-K, B2B-O-09, B2B-O-16)
        rt = await client.get("/api/v1/retailer/restock-trends", headers=r_hdr)
        assert rt.status_code == 200 and "planned_vs_actual" in rt.json()

        perf = await client.get("/api/v1/retailer/performance", headers=r_hdr)
        assert perf.status_code == 200 and "avg_prep_minutes" in perf.json()

        dash = await client.get("/api/v1/analytics/dashboard", params={"category": "Groceries"}, headers=r_hdr)
        assert dash.status_code == 200

        # 4. Bulk catalog update requires admin governance (B2B-C-13 / DB-06)
        a_login = await client.post("/api/v1/auth/login", data={"username": "admin1", "password": "stockali123"})
        a_hdr = {"Authorization": f"Bearer {a_login.json()['access_token']}"}
        assert (
            await client.post(
                "/api/v1/retailer/catalog/bulk",
                json={"items": [{"product_id": pid, "brand": prods[0].get("brand") or "STOCKALI"}]},
                headers=r_hdr,
            )
        ).status_code == 403
        bulk = await client.post(
            "/api/v1/retailer/catalog/bulk",
            json={"items": [{"product_id": pid, "brand": prods[0].get("brand") or "STOCKALI"}]},
            headers=a_hdr,
        )
        assert bulk.status_code == 200 and bulk.json()["updated"] == 1


@pytest.mark.asyncio
async def test_phase4_admin_governance_catalog_and_retention():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        a_login = await client.post("/api/v1/auth/login", data={"username": "admin1", "password": "stockali123"})
        a_hdr = {"Authorization": f"Bearer {a_login.json()['access_token']}"}
        r_login = await client.post("/api/v1/auth/login", data={"username": "retailer1", "password": "stockali123"})
        r_hdr = {"Authorization": f"Bearer {r_login.json()['access_token']}"}

        # Non-admin rejected (403)
        assert (await client.get("/api/v1/admin/catalog/validate", headers=r_hdr)).status_code == 403
        assert (
            await client.post("/api/v1/admin/retention/purge", json={"retention_days": 365}, headers=r_hdr)
        ).status_code == 403

        # Catalog DQ validation
        dq = await client.get("/api/v1/admin/catalog/validate", headers=a_hdr)
        assert dq.status_code == 200 and dq.json()["total_products"] >= 1

        # Category merge (non-destructive no-op category -> Groceries) + AuditLog check
        cm = await client.post(
            "/api/v1/admin/categories/merge",
            json={"source_category": "__nonexistent_cat__", "target_category": "Groceries"},
            headers=a_hdr,
        )
        assert cm.status_code == 200 and cm.json()["reassigned_products"] == 0

        # Retention purge (>3650d safe no-op) + AuditLog check
        rp = await client.post("/api/v1/admin/retention/purge", json={"retention_days": 3650}, headers=a_hdr)
        assert rp.status_code == 200 and "purged_rows" in rp.json()

        logs = (await client.get("/api/v1/admin/audit-logs", headers=a_hdr)).json()
        actions = {l["action"] for l in logs}
        assert "category_merged" in actions and "customer_events_retention_purge" in actions


@pytest.mark.asyncio
async def test_phase5_ds_eda_and_discount_outcomes():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r_login = await client.post("/api/v1/auth/login", data={"username": "retailer1", "password": "stockali123"})
        r_hdr = {"Authorization": f"Bearer {r_login.json()['access_token']}"}

        eda = await client.get("/api/v1/ds/eda-summary", headers=r_hdr)
        assert eda.status_code == 200
        d = eda.json()
        assert "observed_sales" in d and "customer_intent_signals" in d
        assert d["observed_sales"]["total_rows"] >= 1

        disc = await client.get("/api/v1/ds/discount-outcomes", headers=r_hdr)
        assert disc.status_code == 200 and "methodology_note" in disc.json()
