"""Comprehensive Django + DRF + GeoDjango + Redis + MinIO + RBAC parity tests against live STOCKALI DB."""
import uuid
from django.db import connection
from rest_framework.test import APIClient


def _login(client: APIClient, username: str, password: str = "stockali123") -> dict:
    res = client.post("/api/v1/auth/login", {"username": username, "password": password}, format="json")
    assert res.status_code == 200, res.content
    return {"HTTP_AUTHORIZATION": f"Bearer {res.json()['access_token']}"}


def test_django_health_postgis_redis_and_admin():
    client = APIClient()
    root = client.get("/")
    assert root.status_code == 200
    assert "stockali" in root.json()["service"].lower()

    res = client.get("/api/v1/health")
    assert res.status_code == 200
    data = res.json()
    assert data["database"]["connected"] is True
    assert data["database"]["postgis"] is not None
    assert data["redis"]["connected"] is True

    # OpenAPI schema endpoint
    spec = client.get("/openapi.json")
    assert spec.status_code == 200
    assert "paths" in spec.json()

    # Django Admin reachable (redirects unauthenticated user to login)
    adm = client.get("/django-admin/")
    assert adm.status_code in (200, 302)


def test_django_auth_register_me_and_negative_cases():
    client = APIClient()
    # Unauthenticated /auth/me -> 401
    assert client.get("/api/v1/auth/me").status_code == 401
    # Wrong password -> 401
    bad = client.post("/api/v1/auth/login", {"username": "customer1", "password": "wrong-password"}, format="json")
    assert bad.status_code == 401

    # Valid /auth/me
    c_hdr = _login(client, "customer1")
    me = client.get("/api/v1/auth/me", **c_hdr)
    assert me.status_code == 200
    assert me.json()["username"] == "customer1"
    assert me.json()["role"] == "customer"

    # Register new temporary user and clean up
    uname = f"parity_tmp_{uuid.uuid4().hex[:8]}"
    try:
        reg = client.post(
            "/api/v1/auth/register",
            {
                "username": uname,
                "email": f"{uname}@example.com",
                "password": "TempPassword123!",
                "full_name": "Parity Temp User",
                "role": "customer",
            },
            format="json",
        )
        assert reg.status_code == 201, reg.content
        assert reg.json()["username"] == uname
        tok_res = client.post("/api/v1/auth/login", {"username": uname, "password": "TempPassword123!"}, format="json")
        assert tok_res.status_code == 200 and "access_token" in tok_res.json()

        # Duplicate username -> 400 or 409
        dup = client.post(
            "/api/v1/auth/register",
            {
                "username": uname,
                "email": f"{uname}_2@example.com",
                "password": "TempPassword123!",
                "role": "customer",
            },
            format="json",
        )
        assert dup.status_code in (400, 409)
    finally:
        with connection.cursor() as cur:
            cur.execute("DELETE FROM users WHERE username = %s", [uname])


def test_django_auth_rbac_and_all_migrated_domains():
    client = APIClient()
    assert client.get("/api/v1/retailer/stores").status_code == 401

    # Customer login & B2C endpoints
    c_hdr = _login(client, "customer1")
    assert client.get("/api/v1/retailer/stores", **c_hdr).status_code == 403
    assert client.get("/api/v1/admin/audit-logs", **c_hdr).status_code == 403
    assert client.get("/api/v1/customer/profile", **c_hdr).status_code == 200
    assert client.get("/api/v1/customer/shopping-lists", **c_hdr).status_code == 200
    assert client.get("/api/v1/customer/pickups", **c_hdr).status_code == 200
    assert client.get("/api/v1/customer/notifications", **c_hdr).status_code == 200
    assert client.get("/api/v1/customer/trends").status_code == 200
    assert client.get("/api/v1/customer/highlights").status_code == 200

    # Public Catalog & PostGIS Discovery
    stores_pub = client.get("/api/v1/stores?lat=12.9716&lon=77.5946&radius_km=15")
    assert stores_pub.status_code == 200
    assert client.get("/api/v1/stores/geojson?lat=12.9716&lon=77.5946&radius_km=15").status_code == 200
    prods = client.get("/api/v1/products?limit=5").json()
    assert len(prods) >= 1
    assert client.get("/api/v1/products/categories").status_code == 200
    assert client.get("/api/v1/products/autocomplete?q=Rice").status_code == 200
    assert client.get(f"/api/v1/products/{prods[0]['id']}").status_code == 200

    # Retailer B2B endpoints & GraphX / Forecasts
    r_hdr = _login(client, "retailer1")
    assert client.get("/api/v1/admin/audit-logs", **r_hdr).status_code == 403
    stores = client.get("/api/v1/retailer/stores", **r_hdr).json()
    assert len(stores) >= 1
    sid = stores[0]["id"]
    assert client.get(f"/api/v1/inventory/{sid}", **r_hdr).status_code == 200
    assert client.get("/api/v1/inventory/health", **r_hdr).status_code == 200
    assert client.get("/api/v1/retailer/verification", **r_hdr).status_code == 200
    assert client.get("/api/v1/retailer/pickups", **r_hdr).status_code == 200
    assert client.get("/api/v1/retailer/batches", **r_hdr).status_code == 200
    assert client.get("/api/v1/retailer/notifications", **r_hdr).status_code == 200
    assert client.get(f"/api/v1/sales/{sid}", **r_hdr).status_code == 200
    assert client.get("/api/v1/analytics/replenishment", **r_hdr).status_code == 200
    assert client.get(f"/api/v1/forecasts/store/{sid}", **r_hdr).status_code == 200
    assert client.get("/api/v1/graphs", **r_hdr).status_code == 200
    assert client.get("/api/v1/graphs/store-product/summary", **r_hdr).status_code == 200

    # Admin Governance endpoints
    a_hdr = _login(client, "admin1")
    assert client.get("/api/v1/admin/retailers/pending", **a_hdr).status_code == 200
    assert client.get("/api/v1/admin/verifications", **a_hdr).status_code == 200
    assert client.get("/api/v1/admin/audit-logs", **a_hdr).status_code == 200
    assert client.get("/api/v1/admin/support-requests", **a_hdr).status_code == 200

    # Signals, Forecasts & Spark Observability
    assert client.get("/api/v1/signals/summary").status_code == 200
    assert client.get("/api/v1/forecasts/compare").status_code == 200
    obs = client.get("/api/v1/observability/status")
    assert obs.status_code == 200 and obs.json()["spark"]["recent_runs_count"] >= 1
    assert client.get("/api/v1/observability/spark/reconciliation").status_code == 200


def test_django_ds_and_analytics_endpoints():
    client = APIClient()
    c_hdr = _login(client, "customer1")
    r_hdr = _login(client, "retailer1")
    a_hdr = _login(client, "admin1")
    stores = client.get("/api/v1/retailer/stores", **r_hdr).json()
    sid = stores[0]["id"]

    # DS endpoints (retailer & admin allowed)
    for ep in [
        f"/api/v1/ds/abc-xyz?store_id={sid}",
        f"/api/v1/ds/anomalies?store_id={sid}",
        f"/api/v1/ds/discount-outcomes?store_id={sid}",
        "/api/v1/ds/eda-summary",
        f"/api/v1/ds/inventory-health?store_id={sid}",
    ]:
        assert client.get(ep, **r_hdr).status_code == 200, ep
        assert client.get(ep).status_code == 401, ep
        assert client.get(ep, **c_hdr).status_code == 403, ep

    # Analytics endpoints
    assert client.get("/api/v1/analytics/dashboard", **r_hdr).status_code == 200
    assert client.get("/api/v1/analytics/stockouts", **r_hdr).status_code == 200
    assert client.get("/api/v1/analytics/replenishment", **r_hdr).status_code == 200
    assert client.get("/api/v1/analytics/admin/overview", **a_hdr).status_code == 200
    assert client.get("/api/v1/analytics/admin/overview", **r_hdr).status_code == 403
    assert client.get("/api/v1/analytics/admin/overview", **c_hdr).status_code == 403


def test_django_catalog_and_inventory_extra():
    client = APIClient()
    r_hdr = _login(client, "retailer1")
    stores = client.get("/api/v1/retailer/stores", **r_hdr).json()
    sid = stores[0]["id"]
    prods = client.get("/api/v1/products?limit=3").json()
    pid = prods[0]["id"]

    assert client.get(f"/api/v1/stores/{sid}").status_code == 200
    assert client.get(f"/api/v1/stores/{uuid.uuid4()}").status_code == 404
    assert client.get(f"/api/v1/stores/{sid}/inventory").status_code == 200
    assert client.get("/api/v1/products/popular-searches").status_code == 200
    assert client.get(f"/api/v1/products/compare?product_ids={pid}").status_code == 200
    assert client.get(f"/api/v1/products/{pid}/image").status_code in (200, 404)
    assert client.get(f"/api/v1/inventory/{sid}/snapshots", **r_hdr).status_code == 200


def test_django_retailer_extra_endpoints():
    client = APIClient()
    r_hdr = _login(client, "retailer1")
    c_hdr = _login(client, "customer1")
    stores = client.get("/api/v1/retailer/stores", **r_hdr).json()
    sid = stores[0]["id"]

    for ep in [
        "/api/v1/retailer/staff",
        "/api/v1/retailer/batches",
        "/api/v1/retailer/movements",
        "/api/v1/retailer/prices",
        "/api/v1/retailer/discounts",
        "/api/v1/retailer/highlights",
        "/api/v1/retailer/restock-categories",
        "/api/v1/retailer/restock-records",
        "/api/v1/retailer/restock-trends",
        f"/api/v1/retailer/catalog/export-csv?store_id={sid}",
        "/api/v1/retailer/performance",
    ]:
        assert client.get(ep, **r_hdr).status_code == 200, ep
        assert client.get(ep, **c_hdr).status_code == 403, ep

    # POST-only verification/documents endpoint
    assert client.post("/api/v1/retailer/verification/documents", {}, format="json", **r_hdr).status_code in (200, 400)
    assert client.post("/api/v1/retailer/verification/documents", {}, format="json", **c_hdr).status_code == 403

    assert client.post("/api/v1/retailer/notifications/generate", {}, format="json", **r_hdr).status_code == 200
    assert client.post("/api/v1/retailer/pickups/send-reminders", {}, format="json", **r_hdr).status_code == 200
    assert client.post("/api/v1/retailer/pickups/expire-stale", {}, format="json", **r_hdr).status_code == 200


def test_django_customer_extra_endpoints():
    client = APIClient()
    c_hdr = _login(client, "customer1")
    stores = client.get("/api/v1/stores?limit=1").json()
    sid = stores[0]["id"]

    assert client.get(f"/api/v1/customer/stores/{sid}/profile").status_code == 200
    assert client.post("/api/v1/customer/notifications/read-all", {}, format="json", **c_hdr).status_code == 200
    assert client.post("/api/v1/customer/verify-contact", {"channel": "email"}, format="json", **c_hdr).status_code in (200, 400)

    # Shopping list create + edit + delete (with guaranteed cleanup)
    created = client.post(
        "/api/v1/customer/shopping-lists",
        {"store_id": sid, "name": "Parity Test List"},
        format="json",
        **c_hdr,
    )
    assert created.status_code in (200, 201), created.content
    list_id = created.json()["id"]
    try:
        patched = client.patch(f"/api/v1/customer/shopping-lists/{list_id}", {"name": "Parity Test List Edited"}, format="json", **c_hdr)
        assert patched.status_code == 200
    finally:
        deleted = client.delete(f"/api/v1/customer/shopping-lists/{list_id}", **c_hdr)
        assert deleted.status_code in (200, 204)


def test_django_admin_extra_endpoints():
    client = APIClient()
    a_hdr = _login(client, "admin1")
    r_hdr = _login(client, "retailer1")

    for ep in [
        "/api/v1/admin/retailers/pending",
        "/api/v1/admin/verifications",
        "/api/v1/admin/audit-logs",
        "/api/v1/admin/support-requests",
        "/api/v1/admin/catalog/validate",
        "/api/v1/admin/duplicates",
        "/api/v1/admin/settings",
        "/api/v1/admin/stale-inventory",
    ]:
        assert client.get(ep, **a_hdr).status_code == 200, ep
        assert client.get(ep, **r_hdr).status_code == 403, ep


def test_django_intel_graphx_and_observability():
    client = APIClient()
    r_hdr = _login(client, "retailer1")
    stores = client.get("/api/v1/retailer/stores", **r_hdr).json()
    sid = stores[0]["id"]
    prods = client.get("/api/v1/products?limit=1").json()
    pid = prods[0]["id"]

    # Signals & Forecasts
    assert client.get("/api/v1/signals/events").status_code == 200
    assert client.get("/api/v1/signals/summary").status_code == 200
    assert client.get("/api/v1/signals/restock-requests", **r_hdr).status_code == 200
    assert client.get(f"/api/v1/forecasts/store/{sid}", **r_hdr).status_code == 200
    assert client.get(f"/api/v1/forecasts/product/{pid}", **r_hdr).status_code == 200
    assert client.get("/api/v1/forecasts/models/performance").status_code == 200
    assert client.get("/api/v1/forecasts/models/feature-importance").status_code == 200
    assert client.get("/api/v1/forecasts/compare").status_code == 200

    # GraphX
    assert client.get("/api/v1/graphs", **r_hdr).status_code == 200
    assert client.get("/api/v1/graphs/runs", **r_hdr).status_code == 200
    assert client.get("/api/v1/graphs/store-product/summary", **r_hdr).status_code == 200
    verts = client.get("/api/v1/graphs/store-product/vertices", **r_hdr)
    assert verts.status_code == 200
    assert client.get("/api/v1/graphs/store-product/edges", **r_hdr).status_code == 200
    assert client.get("/api/v1/graphs/store-product/communities", **r_hdr).status_code == 200
    assert client.get("/api/v1/graphs/store-product/subgraph", **r_hdr).status_code == 200
    verts_data = verts.json()
    verts_list = verts_data if isinstance(verts_data, list) else verts_data.get("vertices", [])
    if verts_list:
        vid = verts_list[0].get("vertex_id") or verts_list[0].get("id")
        if vid:
            assert client.get(f"/api/v1/graphs/store-product/vertices/{vid}/neighbors", **r_hdr).status_code == 200

    # Observability
    assert client.get("/api/v1/observability/status").status_code == 200
    assert client.get("/api/v1/observability/spark/reconciliation").status_code == 200
    assert client.post("/api/v1/observability/outbox/flush", {}, format="json", **r_hdr).status_code in (200, 403)
