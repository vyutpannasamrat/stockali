"""Comprehensive Django + DRF + GeoDjango + Redis + MinIO + RBAC parity tests against live STOCKALI DB."""
from rest_framework.test import APIClient


def test_django_health_postgis_redis_and_admin():
    client = APIClient()
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    data = res.json()
    assert data["database"]["connected"] is True
    assert data["database"]["postgis"] is not None
    assert data["redis"]["connected"] is True
    # Django Admin reachable (redirects unauthenticated user to login)
    adm = client.get("/django-admin/")
    assert adm.status_code in (200, 302)


def test_django_auth_rbac_and_all_migrated_domains():
    client = APIClient()
    assert client.get("/api/v1/retailer/stores").status_code == 401

    # Customer login & B2C endpoints
    c_tok = client.post("/api/v1/auth/login", {"username": "customer1", "password": "stockali123"}, format="json").json()["access_token"]
    c_hdr = {"HTTP_AUTHORIZATION": f"Bearer {c_tok}"}
    assert client.get("/api/v1/retailer/stores", **c_hdr).status_code == 403
    assert client.get("/api/v1/admin/audit-logs", **c_hdr).status_code == 403
    assert client.get("/api/v1/customer/profile", **c_hdr).status_code == 200
    assert client.get("/api/v1/customer/shopping-lists", **c_hdr).status_code == 200
    assert client.get("/api/v1/customer/pickups", **c_hdr).status_code == 200
    assert client.get("/api/v1/customer/notifications", **c_hdr).status_code == 200
    assert client.get("/api/v1/customer/trends").status_code == 200
    assert client.get("/api/v1/customer/highlights").status_code == 200

    # Public Catalog & PostGIS Discovery
    assert client.get("/api/v1/stores?lat=12.9716&lon=77.5946&radius_km=15").status_code == 200
    assert client.get("/api/v1/stores/geojson?lat=12.9716&lon=77.5946&radius_km=15").status_code == 200
    prods = client.get("/api/v1/products?limit=5").json()
    assert len(prods) >= 1
    assert client.get("/api/v1/products/categories").status_code == 200
    assert client.get("/api/v1/products/autocomplete?q=Rice").status_code == 200
    assert client.get(f"/api/v1/products/{prods[0]['id']}").status_code == 200

    # Retailer B2B endpoints & GraphX / Forecasts
    r_tok = client.post("/api/v1/auth/login", {"username": "retailer1", "password": "stockali123"}, format="json").json()["access_token"]
    r_hdr = {"HTTP_AUTHORIZATION": f"Bearer {r_tok}"}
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
    assert client.get(f"/api/v1/forecasts/{sid}", **r_hdr).status_code == 200
    assert client.get("/api/v1/graphs", **r_hdr).status_code == 200
    assert client.get("/api/v1/graphs/store-product/summary", **r_hdr).status_code == 200

    # Admin Governance endpoints
    a_tok = client.post("/api/v1/auth/login", {"username": "admin1", "password": "stockali123"}, format="json").json()["access_token"]
    a_hdr = {"HTTP_AUTHORIZATION": f"Bearer {a_tok}"}
    assert client.get("/api/v1/admin/retailers", **a_hdr).status_code == 200
    assert client.get("/api/v1/admin/verifications", **a_hdr).status_code == 200
    assert client.get("/api/v1/admin/audit-logs", **a_hdr).status_code == 200
    assert client.get("/api/v1/admin/support", **a_hdr).status_code == 200

    # Signals, Forecasts & Spark Observability
    assert client.get("/api/v1/signals/summary").status_code == 200
    assert client.get("/api/v1/forecasts/compare").status_code == 200
    obs = client.get("/api/v1/observability/status")
    assert obs.status_code == 200 and obs.json()["spark"]["recent_runs_count"] >= 1
    assert client.get("/api/v1/observability/spark/reconciliation").status_code == 200
