"""Integration tests for STOCKALI API endpoints, PostGIS, RBAC, and DB contracts."""
import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app

pytestmark = pytest.mark.asyncio(loop_scope="session")


async def _login(client: AsyncClient, username: str, password: str = "stockali123") -> str:
    resp = await client.post(
        "/api/v1/auth/login",
        data={"username": username, "password": password},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


@pytest.mark.asyncio
async def test_health_postgis_connected():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get("/api/v1/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["database"]["connected"] is True
    assert data["database"]["postgis"] is not None
    assert "[SYNTHETIC]" in data["data_note"]


@pytest.mark.asyncio
async def test_stores_geospatial_and_geojson():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get("/api/v1/stores?lat=12.9716&lon=77.5946&radius_km=25")
        assert resp.status_code == 200
        stores = resp.json()
        assert len(stores) >= 1
        assert stores[0]["distance_km"] is not None
        # Sorted ascending by PostGIS distance
        dists = [s["distance_km"] for s in stores]
        assert dists == sorted(dists)

        geo = await client.get("/api/v1/stores/geojson?lat=12.9716&lon=77.5946&radius_km=25")
        assert geo.status_code == 200
        assert geo.json()["type"] == "FeatureCollection"
        assert len(geo.json()["features"]) == len(stores)


@pytest.mark.asyncio
async def test_products_inventory_and_signals():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        prods_resp = await client.get("/api/v1/products")
        assert prods_resp.status_code == 200
        prods = prods_resp.json()
        assert len(prods) >= 10

        detail_resp = await client.get(f"/api/v1/products/{prods[0]['id']}?lat=12.9716&lon=77.5946")
        assert detail_resp.status_code == 200
        assert len(detail_resp.json()["availability"]) >= 1

        stores_resp = await client.get("/api/v1/stores")
        store_id = stores_resp.json()[0]["id"]

        # Unauthenticated private inventory & signal summary must be rejected (401)
        assert (await client.get(f"/api/v1/inventory/{store_id}")).status_code == 401
        assert (await client.get("/api/v1/signals/summary")).status_code == 401

        admin_token = await _login(client, "admin1")
        hdr = {"Authorization": f"Bearer {admin_token}"}

        inv_resp = await client.get(f"/api/v1/inventory/{store_id}", headers=hdr)
        assert inv_resp.status_code == 200
        assert len(inv_resp.json()) >= 10

        sig_resp = await client.get("/api/v1/signals/summary", headers=hdr)
        assert sig_resp.status_code == 200
        assert "[SYNTHETIC]" in sig_resp.json()["data_note"]


@pytest.mark.asyncio
async def test_rbac_enforcement_and_dashboard():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        cust_token = await _login(client, "customer1")
        admin_token = await _login(client, "admin1")

        # Customer cannot access admin overview or retailer dashboard
        r_forbidden = await client.get(
            "/api/v1/analytics/admin/overview",
            headers={"Authorization": f"Bearer {cust_token}"},
        )
        assert r_forbidden.status_code == 403
        assert (
            await client.get(
                "/api/v1/analytics/dashboard",
                headers={"Authorization": f"Bearer {cust_token}"},
            )
        ).status_code == 403

        # Admin can access admin overview
        r_admin = await client.get(
            "/api/v1/analytics/admin/overview",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert r_admin.status_code == 200
        assert r_admin.json()["data_quality"]["all_synthetic_mode"] is True

        # Dashboard returns real DB KPIs for authorized admin/retailer
        r_dash = await client.get(
            "/api/v1/analytics/dashboard",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert r_dash.status_code == 200
        kpis = r_dash.json()["kpis"]
        assert kpis["total_products"] >= 10
        assert kpis["total_stores"] >= 5
