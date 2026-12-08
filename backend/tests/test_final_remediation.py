"""Regression tests for Phase 2 P0/P1 & partial requirement remediations."""
from __future__ import annotations

import io
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from httpx import ASGITransport, AsyncClient
from openpyxl import Workbook
from sqlalchemy import delete, select, update

from app.core.database import AsyncSessionLocal
from app.main import app
from app.models import Product, Store, StoreProduct, User
from app.models.observability import OutboxEvent
from app.models.platform_v3 import (
    AuditLog,
    Notification,
    PickupRequest,
    PickupRequestItem,
    RestockRecord,
    ShoppingList,
    ShoppingListItem,
    StoreVerification,
    SupportRequest,
)


@pytest.mark.asyncio
async def test_b2b_onboarding_doc_upload_xlsx_import_and_pickup_expiry():
    ret_user = f"fin_ret_{uuid.uuid4().hex[:8]}"
    created_product_ids: list[uuid.UUID] = []
    created_store_id: uuid.UUID | None = None
    created_ticket_id: uuid.UUID | None = None

    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            # 1. B2B-A-01: Business onboarding registration
            reg = await client.post(
                "/api/v1/auth/register",
                json={
                    "username": ret_user,
                    "password": "StrongPassword123!",
                    "role": "retailer",
                    "business_name": "Phagwara Fresh Mart Pvt Ltd",
                    "business_category": "Groceries & Kirana",
                    "gst_number": "03AABCU9603R1ZM",
                    "contact_phone": "+91-98150-12345",
                    "city": "Phagwara",
                },
            )
            assert reg.status_code == 201
            reg_data = reg.json()
            assert reg_data["retailer_status"] == "pending"
            assert reg_data["business_name"] == "Phagwara Fresh Mart Pvt Ltd"
            assert reg_data["city"] == "Phagwara"
            ret_id = reg_data["id"]

            # Admin approves retailer
            a_login = await client.post("/api/v1/auth/login", data={"username": "admin1", "password": "stockali123"})
            a_hdr = {"Authorization": f"Bearer {a_login.json()['access_token']}"}
            appr = await client.post(
                f"/api/v1/admin/retailers/{ret_id}/review",
                json={"decision": "approved", "note": "Verified GST"},
                headers=a_hdr,
            )
            assert appr.status_code == 200

            r_login = await client.post("/api/v1/auth/login", data={"username": ret_user, "password": "StrongPassword123!"})
            r_hdr = {"Authorization": f"Bearer {r_login.json()['access_token']}"}

            # Create owned store
            st_res = await client.post(
                "/api/v1/retailer/stores",
                json={"name": f"Phagwara Hub {ret_user}", "region": "North", "address": "GT Road, Phagwara"},
                headers=r_hdr,
            )
            assert st_res.status_code == 201
            created_store_id = uuid.UUID(st_res.json()["id"])
            sid = str(created_store_id)

            # 2. B2B-A-04: Private verification document upload + retrieval + invalid ext rejection
            bad_up = await client.post(
                "/api/v1/retailer/verification/upload",
                data={"store_id": sid, "doc_type": "Malicious"},
                files={"file": ("evil.html", b"<script>alert(1)</script>", "text/html")},
                headers=r_hdr,
            )
            assert bad_up.status_code == 400

            pdf_bytes = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF"
            good_up = await client.post(
                "/api/v1/retailer/verification/upload",
                data={"store_id": sid, "doc_type": "GST Certificate"},
                files={"file": ("gst_cert.pdf", pdf_bytes, "application/pdf")},
                headers=r_hdr,
            )
            assert good_up.status_code == 200
            doc_id = good_up.json()["doc_id"]

            dl_res = await client.get(f"/api/v1/retailer/verification/documents/{sid}/{doc_id}", headers=r_hdr)
            assert dl_res.status_code == 200
            assert dl_res.headers.get("x-content-type-options") == "nosniff"
            assert dl_res.content == pdf_bytes

            # Cross-retailer download blocked (retailer1 cannot read ret_user's verification doc)
            r1_login = await client.post("/api/v1/auth/login", data={"username": "retailer1", "password": "stockali123"})
            r1_hdr = {"Authorization": f"Bearer {r1_login.json()['access_token']}"}
            assert (await client.get(f"/api/v1/retailer/verification/documents/{sid}/{doc_id}", headers=r1_hdr)).status_code == 403

            # 3. B2B-C-04: Store-specific product ownership
            sku_own = f"FIN-{uuid.uuid4().hex[:8].upper()}"
            forb_prod = await client.post(
                "/api/v1/products",
                json={
                    "sku": sku_own,
                    "name": "Cross Store Blocked",
                    "category": "Groceries",
                    "unit_price": 50.0,
                    "unit_cost": 30.0,
                    "store_id": sid,
                },
                headers=r1_hdr,
            )
            assert forb_prod.status_code == 403

            ok_prod = await client.post(
                "/api/v1/products",
                json={
                    "sku": sku_own,
                    "name": "Phagwara Store Special",
                    "category": "Groceries",
                    "unit_price": 50.0,
                    "unit_cost": 30.0,
                    "store_id": sid,
                },
                headers=r_hdr,
            )
            assert ok_prod.status_code == 201
            assert ok_prod.json()["owner_store_id"] == sid
            assert ok_prod.json()["is_store_specific"] is True
            created_product_ids.append(uuid.UUID(ok_prod.json()["id"]))

            # 4. B2B-C-14: Excel (.xlsx) import — invalid row rolls back; valid workbook commits
            wb_bad = Workbook()
            ws_bad = wb_bad.active
            ws_bad.append(["sku", "name", "category", "unit_price", "unit_cost", "current_stock"])
            bad_sku = f"XLSXBAD-{uuid.uuid4().hex[:6].upper()}"
            ws_bad.append([bad_sku, "Valid Row", "Groceries", 120, 80, 15])
            ws_bad.append([f"XLSXERR-{uuid.uuid4().hex[:6].upper()}", "Bad Price Row", "Groceries", -5, 10, 5])
            buf_bad = io.BytesIO()
            wb_bad.save(buf_bad)

            bad_imp = await client.post(
                "/api/v1/retailer/catalog/import-file",
                data={"preview": "false", "store_id": sid},
                files={"file": ("bad_catalog.xlsx", buf_bad.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
                headers=r_hdr,
            )
            assert bad_imp.status_code == 400
            assert bad_imp.json()["detail"]["errors"][0]["row"] == 3

            # Verify atomic rollback: bad_sku must NOT exist in DB
            async with AsyncSessionLocal() as db:
                assert (await db.execute(select(Product).where(Product.sku == bad_sku))).scalar_one_or_none() is None

            wb_ok = Workbook()
            ws_ok = wb_ok.active
            ws_ok.append(["sku", "name", "category", "unit_price", "unit_cost", "current_stock"])
            ok_sku = f"XLSXOK-{uuid.uuid4().hex[:6].upper()}"
            ws_ok.append([ok_sku, "Phagwara Jaggery 1kg", "Groceries", 95, 65, 25])
            buf_ok = io.BytesIO()
            wb_ok.save(buf_ok)

            prev_imp = await client.post(
                "/api/v1/retailer/catalog/import-file",
                data={"preview": "true", "store_id": sid},
                files={"file": ("ok_catalog.xlsx", buf_ok.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
                headers=r_hdr,
            )
            assert prev_imp.status_code == 200
            assert prev_imp.json()["valid_count"] == 1

            ok_imp = await client.post(
                "/api/v1/retailer/catalog/import-file",
                data={"preview": "false", "store_id": sid},
                files={"file": ("ok_catalog.xlsx", buf_ok.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
                headers=r_hdr,
            )
            assert ok_imp.status_code == 200
            assert ok_imp.json()["created"] == 1
            assert ok_imp.json()["linked_to_store"] == 1

            async with AsyncSessionLocal() as db:
                imp_prod = (await db.execute(select(Product).where(Product.sku == ok_sku))).scalar_one()
                created_product_ids.append(imp_prod.id)
                imp_pid = str(imp_prod.id)

            # 5. B2B-N-13: Automatic pickup expiry + reservation release + idempotency
            c_login = await client.post("/api/v1/auth/login", data={"username": "customer1", "password": "stockali123"})
            c_hdr = {"Authorization": f"Bearer {c_login.json()['access_token']}"}
            sl_r = await client.post(
                "/api/v1/customer/shopping-lists",
                json={"store_id": sid, "title": "Expiry Test", "items": [{"product_id": imp_pid, "quantity": 4}]},
                headers=c_hdr,
            )
            assert sl_r.status_code == 201
            pk_r = await client.post(f"/api/v1/customer/shopping-lists/{sl_r.json()['id']}/submit", headers=c_hdr)
            pk_id = pk_r.json()["pickup_request_id"]
            assert (await client.post(f"/api/v1/retailer/pickups/{pk_id}/status", json={"status": "accepted"}, headers=r_hdr)).status_code == 200

            async with AsyncSessionLocal() as db:
                await db.execute(
                    update(PickupRequest)
                    .where(PickupRequest.id == uuid.UUID(pk_id))
                    .values(expires_at=datetime.now(timezone.utc) - timedelta(minutes=10))
                )
                await db.commit()

            exp_res = await client.post("/api/v1/retailer/pickups/expire-stale", headers=r_hdr)
            assert exp_res.status_code == 200
            assert exp_res.json()["expired_count"] >= 1

            async with AsyncSessionLocal() as db:
                pk_after = (await db.execute(select(PickupRequest).where(PickupRequest.id == uuid.UUID(pk_id)))).scalar_one()
                sp_after = (
                    await db.execute(select(StoreProduct).where(StoreProduct.store_id == created_store_id, StoreProduct.product_id == uuid.UUID(imp_pid)))
                ).scalar_one()
                assert pk_after.status == "expired"
                assert sp_after.reserved_stock == 0

            # Idempotent second run
            exp_res2 = await client.post("/api/v1/retailer/pickups/expire-stale", headers=r_hdr)
            assert exp_res2.status_code == 200
            assert exp_res2.json()["expired_count"] == 0

            # 6. Scheduled notifications + SHR-E-05 listing report
            notif_res = await client.post("/api/v1/retailer/notifications/generate", headers=r_hdr)
            assert notif_res.status_code == 200

            rep_res = await client.post(
                "/api/v1/customer/reports",
                json={"store_id": sid, "product_id": imp_pid, "reason": "Price mismatch", "details": "Shelf tag showed lower price."},
                headers=c_hdr,
            )
            assert rep_res.status_code == 201
            created_ticket_id = uuid.UUID(rep_res.json()["id"])
    finally:
        async with AsyncSessionLocal() as db:
            if created_ticket_id:
                await db.execute(delete(SupportRequest).where(SupportRequest.id == created_ticket_id))
            if created_store_id:
                pks = (await db.execute(select(PickupRequest.id).where(PickupRequest.store_id == created_store_id))).scalars().all()
                if pks:
                    await db.execute(delete(PickupRequestItem).where(PickupRequestItem.pickup_request_id.in_(pks)))
                    await db.execute(delete(PickupRequest).where(PickupRequest.id.in_(pks)))
                sls = (await db.execute(select(ShoppingList.id).where(ShoppingList.store_id == created_store_id))).scalars().all()
                if sls:
                    await db.execute(delete(ShoppingListItem).where(ShoppingListItem.shopping_list_id.in_(sls)))
                    await db.execute(delete(ShoppingList).where(ShoppingList.id.in_(sls)))
                await db.execute(delete(StoreVerification).where(StoreVerification.store_id == created_store_id))
                await db.execute(delete(StoreProduct).where(StoreProduct.store_id == created_store_id))
                await db.execute(delete(Store).where(Store.id == created_store_id))
            if created_product_ids:
                await db.execute(delete(StoreProduct).where(StoreProduct.product_id.in_(created_product_ids)))
                await db.execute(delete(Product).where(Product.id.in_(created_product_ids)))
            await db.execute(delete(User).where(User.username == ret_user))
            await db.commit()
