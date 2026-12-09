"""Stage 16 product completion tests: SUP-01 Supplier Portal, B2C-B-13 Recent Searches, B2B-L-05 Price Scenarios."""
import uuid
from datetime import date
from django.conf import settings
from django.db import connection
from rest_framework.test import APIClient
from core.models import Product, RestockRecord, Store


def _login(client: APIClient, username: str, password: str = "stockali123") -> dict:
    res = client.post("/api/v1/auth/login", {"username": username, "password": password}, format="json")
    assert res.status_code == 200, res.content
    return {"HTTP_AUTHORIZATION": f"Bearer {res.json()['access_token']}"}


def test_stage16_login_throttle_configured():
    assert "login" in settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]


def test_stage16_supplier_portal_lifecycle_and_rbac():
    client = APIClient()
    c_hdr = _login(client, "customer1")
    assert client.get("/api/v1/supplier/orders", **c_hdr).status_code == 403

    sup_name = f"sup_stage16_{uuid.uuid4().hex[:6]}"
    reg = client.post(
        "/api/v1/auth/register",
        {"username": sup_name, "password": "SupplierPass123!", "role": "supplier"},
        format="json",
    )
    assert reg.status_code == 201
    assert reg.json()["role"] == "supplier"
    s_hdr = _login(client, sup_name, "SupplierPass123!")

    st = Store.objects.first()
    pr = Product.objects.first()
    rr = RestockRecord.objects.create(store_id=st.id, product_id=pr.id, ordered_qty=12, planned_restock_date=date.today())
    try:
        lst = client.get("/api/v1/supplier/orders", **s_hdr)
        assert lst.status_code == 200
        assert any(o["id"] == str(rr.id) for o in lst.json()["orders"])

        for dec, expected in [("accept", "accepted"), ("dispatch", "dispatched"), ("delivered", "delivered")]:
            res = client.post(f"/api/v1/supplier/orders/{rr.id}/decision", {"decision": dec}, format="json", **s_hdr)
            assert res.status_code == 200
            assert res.json()["decision"] == expected
            assert res.json()["supplier_confirmed"] is True
    finally:
        RestockRecord.objects.filter(id=rr.id).delete()
        with connection.cursor() as cur:
            cur.execute("DELETE FROM users WHERE username = %s", [sup_name])


def test_stage16_recent_searches_and_price_scenarios():
    client = APIClient()
    c_hdr = _login(client, "customer1")
    r_hdr = _login(client, "retailer1")

    # B2C-B-13 recent searches
    post = client.post("/api/v1/customer/recent-searches", {"query": "Basmati Rice"}, format="json", **c_hdr)
    assert post.status_code == 200
    assert "Basmati Rice" in post.json()["recent_searches"]
    get_res = client.get("/api/v1/customer/recent-searches", **c_hdr)
    assert get_res.status_code == 200
    assert "Basmati Rice" in get_res.json()["recent_searches"]

    # B2B-L-05 price scenarios
    scen = client.get("/api/v1/ds/price-scenarios", **r_hdr)
    assert scen.status_code == 200
    assert scen.json()["data_note"] == "[SYNTHETIC]"
