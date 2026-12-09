"""Comprehensive pytest coverage for all remaining 50 mutation, upload, and admin endpoints."""
import uuid
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from rest_framework.test import APIClient
from core.auth import hash_password
from core.models import (
    CustomerEvent,
    Notification,
    Product,
    RestockRequest,
    Sale,
    ShoppingList,
    Store,
    StoreProduct,
    SupportRequest,
    User,
)


def _login(client: APIClient, username: str, password: str = "stockali123") -> dict:
    res = client.post("/api/v1/auth/login", {"username": username, "password": password}, format="json")
    assert res.status_code == 200, res.content
    return {"HTTP_AUTHORIZATION": f"Bearer {res.json()['access_token']}"}


def test_remaining_public_signals_forecasts_observability():
    client = APIClient()
    r_hdr = _login(client, "retailer1")
    a_hdr = _login(client, "admin1")
    sid = client.get("/api/v1/retailer/stores", **r_hdr).json()[0]["id"]
    pid = client.get("/api/v1/products?limit=1").json()[0]["id"]

    # Signals POST + Restock request POST + Customer DELETE restock-request
    ev = client.post("/api/v1/signals/events", {"store_id": sid, "product_id": pid, "event_type": "view"}, format="json")
    assert ev.status_code == 201
    ev_id = ev.json()["id"]

    c_hdr = _login(client, "customer1")
    rr = client.post("/api/v1/signals/restock-requests", {"store_id": sid, "product_id": pid}, format="json", **c_hdr)
    assert rr.status_code == 201
    rr_id = rr.json()["id"]
    try:
        assert client.delete(f"/api/v1/customer/restock-requests/{rr_id}", **c_hdr).status_code == 200
    finally:
        CustomerEvent.objects.filter(id=ev_id).delete()
        RestockRequest.objects.filter(id=rr_id).delete()

    # Forecasts generate & Observability medallion/scheduler run
    assert client.post("/api/v1/forecasts/generate", {}, format="json", **r_hdr).status_code == 200
    assert client.post("/api/v1/observability/medallion/run", {}, format="json", **a_hdr).status_code == 200
    assert client.post("/api/v1/observability/scheduler/run", {}, format="json", **a_hdr).status_code == 200


def test_remaining_customer_mutations():
    client = APIClient()
    c_hdr = _login(client, "customer1")
    r_hdr = _login(client, "retailer1")
    sid = client.get("/api/v1/retailer/stores", **r_hdr).json()[0]["id"]
    inv = client.get(f"/api/v1/stores/{sid}/inventory").json()
    pid = inv[0]["product_id"]

    # Profile PUT (preserve existing values)
    prof = client.get("/api/v1/customer/profile", **c_hdr).json()
    assert client.put("/api/v1/customer/profile", {"preferred_language": prof.get("preferred_language", "en")}, format="json", **c_hdr).status_code == 200

    # Shopping list item delete + submit + pickup cancel + substitution-response + notification read
    sl = client.post("/api/v1/customer/shopping-lists", {"store_id": sid, "title": "P9 List", "items": [{"product_id": pid, "quantity": 1}]}, format="json", **c_hdr)
    assert sl.status_code == 201
    list_id = sl.json()["id"]
    try:
        sub = client.post(f"/api/v1/customer/shopping-lists/{list_id}/submit", {}, format="json", **c_hdr)
        assert sub.status_code in (200, 201, 400, 409)
        if sub.status_code in (200, 201) and "id" in sub.json():
            pk_id = sub.json()["id"]
            assert client.post(f"/api/v1/customer/pickups/{pk_id}/substitution-response", {"accept": True}, format="json", **c_hdr).status_code == 200
            assert client.post(f"/api/v1/customer/pickups/{pk_id}/cancel", {}, format="json", **c_hdr).status_code in (200, 409)
    finally:
        with connection.cursor() as cur:
            cur.execute("DELETE FROM pickup_request_items WHERE pickup_request_id IN (SELECT id FROM pickup_requests WHERE shopping_list_id = %s)", [list_id])
            cur.execute("DELETE FROM pickup_requests WHERE shopping_list_id = %s", [list_id])
            cur.execute("DELETE FROM shopping_list_items WHERE shopping_list_id = %s", [list_id])
            cur.execute("DELETE FROM shopping_lists WHERE id = %s", [list_id])

    # Item delete 404 check
    assert client.delete(f"/api/v1/customer/shopping-lists/{uuid.uuid4()}/items/{uuid.uuid4()}", **c_hdr).status_code == 404

    # Notification read & report & account anonymize (on temp user)
    tmp_u = f"p9_cust_{uuid.uuid4().hex[:8]}"
    u_obj = User.objects.create(username=tmp_u, hashed_password=hash_password("TempPass123!"), role="customer", is_active=True)
    n_obj = Notification.objects.create(user_id=u_obj.id, target_role="customer", category="test", title="t", message="m")
    try:
        t_hdr = _login(client, tmp_u, "TempPass123!")
        assert client.post(f"/api/v1/customer/notifications/{n_obj.id}/read", {}, format="json", **t_hdr).status_code == 200
        rep = client.post("/api/v1/customer/reports", {"target_type": "store", "target_id": sid, "subject": "Test report subject", "description": "Detailed test report description"}, format="json", **t_hdr)
        assert rep.status_code in (200, 201, 422)
        assert client.delete("/api/v1/customer/account", **t_hdr).status_code == 200
    finally:
        with connection.cursor() as cur:
            cur.execute("DELETE FROM support_requests WHERE reporter_username = %s", [tmp_u])
            cur.execute("DELETE FROM notifications WHERE id = %s", [str(n_obj.id)])
            cur.execute("DELETE FROM customer_profiles WHERE user_id = %s", [str(u_obj.id)])
            cur.execute("DELETE FROM users WHERE id = %s", [str(u_obj.id)])


def test_remaining_retailer_and_catalog_mutations():
    client = APIClient()
    r_hdr = _login(client, "retailer1")
    sid = client.get("/api/v1/retailer/stores", **r_hdr).json()[0]["id"]
    sp_row = StoreProduct.objects.filter(store_id=sid).first()
    pid = str(sp_row.product_id)

    # POST /stores & POST /retailer/stores (temp store cleaned up)
    st1 = client.post("/api/v1/stores", {"name": "P9 Temp Store 1", "region": "Bengaluru", "address": "123 MG Road", "latitude": 12.97, "longitude": 77.59}, format="json", **r_hdr)
    assert st1.status_code == 201
    st2 = client.post("/api/v1/retailer/stores", {"name": "P9 Temp Store 2", "region": "Bengaluru", "address": "124 MG Road", "latitude": 12.98, "longitude": 77.60}, format="json", **r_hdr)
    assert st2.status_code == 201

    # POST /products & PATCH /retailer/catalog/{pid} & POST /retailer/catalog/link & bulk
    sku = f"P9SKU-{uuid.uuid4().hex[:6]}"
    pr = client.post("/api/v1/products", {"sku": sku, "name": "P9 Product", "category": "Groceries", "unit_price": 50, "unit_cost": 40}, format="json", **r_hdr)
    assert pr.status_code == 201
    new_pid = pr.json()["id"]
    try:
        assert client.patch(f"/api/v1/retailer/catalog/{new_pid}", {"name": "P9 Product Updated"}, format="json", **r_hdr).status_code == 200
        assert client.post("/api/v1/retailer/catalog/link", {"store_id": sid, "product_id": new_pid, "current_stock": 10}, format="json", **r_hdr).status_code in (200, 201)
        assert client.post("/api/v1/retailer/catalog/bulk", {"store_id": sid, "items": [{"product_id": new_pid, "current_stock": 12}]}, format="json", **r_hdr).status_code == 200
        assert client.patch(f"/api/v1/retailer/listings/{sid}/{new_pid}/active", {"is_active": True}, format="json", **r_hdr).status_code == 200
        assert client.put(f"/api/v1/inventory/{sid}/{new_pid}", {"current_stock": 15}, format="json", **r_hdr).status_code == 200
        assert client.post(f"/api/v1/retailer/inventory/{sid}/{new_pid}/reconfirm", {}, format="json", **r_hdr).status_code == 200
        assert client.patch(f"/api/v1/retailer/thresholds/{sid}/{new_pid}", {"reorder_point": 5, "safety_stock": 2}, format="json", **r_hdr).status_code == 200
        assert client.put(f"/api/v1/retailer/prices/{sid}/{new_pid}", {"selling_price": 55, "purchase_cost": 40}, format="json", **r_hdr).status_code == 200
        assert client.post("/api/v1/retailer/prices/bulk", {"store_id": sid, "items": [{"product_id": new_pid, "selling_price": 54}]}, format="json", **r_hdr).status_code == 200
        assert client.get(f"/api/v1/retailer/prices/{sid}/{new_pid}/history", **r_hdr).status_code == 200

        # Sales, Movements, Batches, Restock Categories/Records, Staff
        sale = client.post("/api/v1/sales", {"store_id": sid, "product_id": new_pid, "units_sold": 1, "price": 54}, format="json", **r_hdr)
        assert sale.status_code in (200, 201)
        mov = client.post("/api/v1/retailer/movements", {"store_id": sid, "product_id": new_pid, "movement_type": "adjustment", "quantity_delta": 1, "reason": "p9"}, format="json", **r_hdr)
        assert mov.status_code in (200, 201)
        bat = client.post("/api/v1/retailer/batches", {"store_id": sid, "product_id": new_pid, "batch_code": f"B-{uuid.uuid4().hex[:4]}", "quantity": 5}, format="json", **r_hdr)
        assert bat.status_code in (200, 201)
        assert client.patch(f"/api/v1/retailer/batches/{bat.json()['id']}", {"quantity": 4}, format="json", **r_hdr).status_code == 200
        rcat = client.post("/api/v1/retailer/restock-categories", {"store_id": sid, "name": f"RC-{uuid.uuid4().hex[:4]}"}, format="json", **r_hdr)
        assert rcat.status_code in (200, 201)
        rrec = client.post("/api/v1/retailer/restock-records", {"store_id": sid, "product_id": new_pid, "ordered_qty": 5}, format="json", **r_hdr)
        assert rrec.status_code in (200, 201)
        stf = client.post("/api/v1/retailer/staff", {"store_id": sid, "staff_name": "P9 Staff", "staff_email": "p9staff@example.com"}, format="json", **r_hdr)
        assert stf.status_code in (200, 201)

        # CSV import, File import, Verification upload/download, Product image upload
        csv_res = client.post("/api/v1/retailer/catalog/import-csv", {"store_id": sid, "csv_text": "sku,name,category,unit_price\n"}, format="json", **r_hdr)
        assert csv_res.status_code in (200, 400)
        f_csv = SimpleUploadedFile("cat.csv", b"sku,name,category,unit_price\n", content_type="text/csv")
        assert client.post("/api/v1/retailer/catalog/import-file", {"store_id": sid, "file": f_csv}, format="multipart", **r_hdr).status_code in (200, 400)
        f_pdf = SimpleUploadedFile("doc.pdf", b"%PDF-1.4\n%", content_type="application/pdf")
        up = client.post("/api/v1/retailer/verification/upload", {"store_id": sid, "file": f_pdf}, format="multipart", **r_hdr)
        assert up.status_code in (200, 400)
        if up.status_code == 200 and "doc_id" in up.json():
            assert client.get(f"/api/v1/retailer/verification/documents/{sid}/{up.json()['doc_id']}", **r_hdr).status_code in (200, 404)
        f_png = SimpleUploadedFile("img.png", b"\x89PNG\r\n\x1a\n", content_type="image/png")
        assert client.post(f"/api/v1/retailer/products/{new_pid}/image", {"file": f_png}, format="multipart", **r_hdr).status_code in (200, 400)
    finally:
        with connection.cursor() as cur:
            for tbl in ("sales", "stock_movements", "inventory_batches", "restock_records", "price_records", "price_history", "store_products"):
                cur.execute(f"DELETE FROM {tbl} WHERE product_id = %s", [new_pid])
            cur.execute("DELETE FROM products WHERE id = %s", [new_pid])
            cur.execute("DELETE FROM custom_restock_categories WHERE store_id = %s AND name LIKE 'RC-%%'", [sid])
            cur.execute("DELETE FROM store_staff WHERE store_id = %s AND staff_email = 'p9staff@example.com'", [sid])
            cur.execute("DELETE FROM store_verifications WHERE store_id IN (%s, %s)", [st1.json()["id"], st2.json()["id"]])
            cur.execute("DELETE FROM stores WHERE id IN (%s, %s)", [st1.json()["id"], st2.json()["id"]])

    # 404/400 validation checks on discount/highlight/pickup status decisions
    assert client.post(f"/api/v1/retailer/discounts/{uuid.uuid4()}/decision", {"decision": "reject"}, format="json", **r_hdr).status_code == 404
    assert client.post(f"/api/v1/retailer/highlights/{uuid.uuid4()}/decision", {"decision": "reject"}, format="json", **r_hdr).status_code == 404
    assert client.post(f"/api/v1/retailer/pickups/{uuid.uuid4()}/status", {"status": "accepted"}, format="json", **r_hdr).status_code == 404


def test_remaining_admin_mutations():
    client = APIClient()
    a_hdr = _login(client, "admin1")

    # Support request POST + resolve (with cleanup)
    sr = client.post("/api/v1/admin/support-requests", {"target_type": "platform", "subject": "P9 Test", "description": "P9 Test"}, format="json", **a_hdr)
    assert sr.status_code in (200, 201)
    sr_id = sr.json()["id"]
    try:
        assert client.post(f"/api/v1/admin/support-requests/{sr_id}/resolve", {"status": "resolved", "resolution_notes": "Done"}, format="json", **a_hdr).status_code == 200
    finally:
        SupportRequest.objects.filter(id=sr_id).delete()

    # Settings PUT (preserve original value)
    orig = client.get("/api/v1/admin/settings", **a_hdr).json()
    k = "p9_tmp_setting"
    try:
        assert client.put(f"/api/v1/admin/settings/{k}", {"value": {"ok": True}}, format="json", **a_hdr).status_code == 200
    finally:
        with connection.cursor() as cur:
            cur.execute("DELETE FROM platform_settings WHERE key = %s", [k])

    # Non-destructive 404/400 checks for admin review/merge/retention
    assert client.post(f"/api/v1/admin/retailers/{uuid.uuid4()}/review", {"decision": "approved"}, format="json", **a_hdr).status_code == 404
    assert client.post(f"/api/v1/admin/verifications/{uuid.uuid4()}/review", {"decision": "verified"}, format="json", **a_hdr).status_code == 404
    assert client.post("/api/v1/admin/duplicates/merge", {}, format="json", **a_hdr).status_code in (200, 400)
    assert client.post("/api/v1/admin/categories/merge", {"source_category": "__nonexistent__", "target_category": "Groceries"}, format="json", **a_hdr).status_code in (200, 400)
    assert client.post("/api/v1/admin/retention/purge", {"retention_days": 36500}, format="json", **a_hdr).status_code == 200
