"""Phase 3 Verification Tests: Scala 2.13 GraphX Outputs, Reconciliation, Privacy, RBAC & Bounded API."""
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select

from app.core.database import AsyncSessionLocal
from app.lakehouse.storage import GOLD_BUCKET, read_all_parquet_in_prefix
from app.main import app
from app.models import Product, Store, StoreProduct


@pytest.mark.asyncio
async def test_graphx_parquet_integrity_reconciliation_and_privacy():
    async with AsyncSessionLocal() as db:
        n_stores = (await db.execute(select(func.count(Store.id)))).scalar_one()
        n_products = (await db.execute(select(func.count(Product.id)))).scalar_one()
        n_sp = (await db.execute(select(func.count(StoreProduct.id)))).scalar_one()

    # 1. Product Association
    pa_v = read_all_parquet_in_prefix(GOLD_BUCKET, "graphx/product-association/latest/vertices/")
    pa_e = read_all_parquet_in_prefix(GOLD_BUCKET, "graphx/product-association/latest/edges/")
    assert len(pa_v) == n_products
    assert pa_v["vertex_id"].nunique() == len(pa_v)
    if not pa_e.empty:
        vset = set(pa_v["vertex_id"].tolist())
        assert set(pa_e["src_vertex_id"]).issubset(vset)
        assert set(pa_e["dst_vertex_id"]).issubset(vset)

    # 2. Store-Product Bipartite
    sp_v = read_all_parquet_in_prefix(GOLD_BUCKET, "graphx/store-product/latest/vertices/")
    sp_e = read_all_parquet_in_prefix(GOLD_BUCKET, "graphx/store-product/latest/edges/")
    assert len(sp_v) == n_stores + n_products
    assert len(sp_e) == n_sp
    assert sp_v["vertex_id"].nunique() == len(sp_v)
    sp_vset = set(sp_v["vertex_id"].tolist())
    assert set(sp_e["src_vertex_id"]).issubset(sp_vset)
    assert set(sp_e["dst_vertex_id"]).issubset(sp_vset)

    # 3. Customer-Interest Privacy & Integrity
    ci_v = read_all_parquet_in_prefix(GOLD_BUCKET, "graphx/customer-interest/latest/vertices/")
    ci_e = read_all_parquet_in_prefix(GOLD_BUCKET, "graphx/customer-interest/latest/edges/")
    assert not ci_v.empty and not ci_e.empty
    assert ci_v["vertex_id"].nunique() == len(ci_v)
    sess_rows = ci_v[ci_v["vertex_type"] == "session"]
    assert not sess_rows.empty
    assert sess_rows["entity_id"].str.startswith("sess_").all()
    assert not ci_v["label"].astype(str).str.contains("@").any()


@pytest.mark.asyncio
async def test_graph_api_endpoints_pagination_neighbors_and_rbac():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Unauthenticated rejected
        r_unauth = await client.get("/api/v1/graphs")
        assert r_unauth.status_code == 401

        # Customer role rejected (dashboard-only intelligence)
        cust_login = await client.post(
            "/api/v1/auth/login",
            data={"username": "customer1", "password": "stockali123"},
        )
        assert cust_login.status_code == 200
        cust_hdr = {"Authorization": f"Bearer {cust_login.json()['access_token']}"}
        r_cust = await client.get("/api/v1/graphs", headers=cust_hdr)
        assert r_cust.status_code == 403

        # Retailer allowed
        ret_login = await client.post(
            "/api/v1/auth/login",
            data={"username": "retailer1", "password": "stockali123"},
        )
        assert ret_login.status_code == 200
        hdr = {"Authorization": f"Bearer {ret_login.json()['access_token']}"}

        # Invalid graph type rejected
        r_bad = await client.get("/api/v1/graphs/unknown-graph/summary", headers=hdr)
        assert r_bad.status_code == 400

        # List graphs & runs
        r_list = await client.get("/api/v1/graphs", headers=hdr)
        assert r_list.status_code == 200
        graphs = r_list.json()["graphs"]
        assert len(graphs) == 3
        assert all(g["available"] for g in graphs)

        r_runs = await client.get("/api/v1/graphs/runs", headers=hdr)
        assert r_runs.status_code == 200
        assert len(r_runs.json()["runs"]) >= 3

        # Summary, vertices pagination, edges, communities, neighbors, bounded subgraph
        async with AsyncSessionLocal() as db:
            n_stores = (await db.execute(select(func.count(Store.id)))).scalar_one()
            n_products = (await db.execute(select(func.count(Product.id)))).scalar_one()
            n_sp = (await db.execute(select(func.count(StoreProduct.id)))).scalar_one()
        expected_verts = n_stores + n_products

        r_sum = await client.get("/api/v1/graphs/store-product/summary", headers=hdr)
        assert r_sum.status_code == 200
        assert r_sum.json()["summary"]["vertex_count"] == expected_verts
        assert r_sum.json()["summary"]["edge_count"] == n_sp

        r_verts = await client.get("/api/v1/graphs/store-product/vertices?limit=20&offset=0", headers=hdr)
        assert r_verts.status_code == 200
        v_data = r_verts.json()
        assert len(v_data["items"]) == 20
        assert v_data["total"] == expected_verts

        connected_v = next((it for it in v_data["items"] if not it.get("is_isolated")), v_data["items"][0])
        first_vid = connected_v["vertex_id"]
        r_neigh = await client.get(f"/api/v1/graphs/store-product/vertices/{first_vid}/neighbors", headers=hdr)
        assert r_neigh.status_code == 200
        assert len(r_neigh.json()["neighbors"]) >= 1

        # Large customer-interest graph must be bounded by subgraph endpoint
        r_sub = await client.get("/api/v1/graphs/customer-interest/subgraph?max_edges=40", headers=hdr)
        assert r_sub.status_code == 200
        sub = r_sub.json()
        assert len(sub["edges"]) <= 40
        assert sub["sampled"] is True
        assert sub["total_vertices"] > 1000
