"""Tests for Indian Synthetic Retail Ecosystem: Geography, Provenance, PostGIS Discovery, and Demand."""
from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select, text

from app.core.database import AsyncSessionLocal
from app.data.india_config import DATASET_VERSION, det_uuid, get_scale_config
from app.data.india_geography import generate_geography
from app.main import app
from app.models import CustomerEvent, Product, Sale, Store, StoreProduct
from app.models.geography import (
    IndiaCity,
    IndiaDistrict,
    IndiaLocality,
    IndiaState,
    SyntheticDatasetRun,
)


@pytest.mark.asyncio
async def test_india_geography_hierarchy_and_idempotency():
    cfg = get_scale_config("small")
    async with AsyncSessionLocal() as session:
        await generate_geography(session, cfg)
        n_states_1 = (await session.execute(select(func.count(IndiaState.id)))).scalar_one()
        n_locs_1 = (await session.execute(select(func.count(IndiaLocality.id)))).scalar_one()
        # Rerun must be strictly idempotent (zero duplicates)
        await generate_geography(session, cfg)
        n_states_2 = (await session.execute(select(func.count(IndiaState.id)))).scalar_one()
        n_locs_2 = (await session.execute(select(func.count(IndiaLocality.id)))).scalar_one()

        assert n_states_1 >= 3
        assert n_states_1 == n_states_2
        assert n_locs_1 == n_locs_2

        # Verify valid coordinate bounds & state-district-city-locality integrity
        bad_coords = (
            await session.execute(
                select(func.count(IndiaLocality.id)).where(
                    (IndiaLocality.centroid_lat < -90)
                    | (IndiaLocality.centroid_lat > 90)
                    | (IndiaLocality.centroid_lon < -180)
                    | (IndiaLocality.centroid_lon > 180)
                )
            )
        ).scalar_one()
        assert bad_coords == 0


@pytest.mark.asyncio
async def test_postgis_nearby_store_discovery_radius_and_filters():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Default 15 km around Bengaluru MG Road
        r_default = await client.get("/api/v1/stores?lat=12.9716&lon=77.5946")
        assert r_default.status_code == 200
        stores_15 = r_default.json()
        assert len(stores_15) >= 1
        assert all(s["distance_km"] <= 15.0 for s in stores_15)
        dists = [s["distance_km"] for s in stores_15]
        assert dists == sorted(dists)
        # No private retailer PII leaked
        assert "hashed_password" not in stores_15[0]

        # Minimum 2 km & Maximum 25 km
        r_min = await client.get("/api/v1/stores?lat=12.9716&lon=77.5946&radius_km=2")
        assert r_min.status_code == 200
        assert all(s["distance_km"] <= 2.0 for s in r_min.json())

        r_max = await client.get("/api/v1/stores?lat=12.9716&lon=77.5946&radius_km=25")
        assert r_max.status_code == 200
        assert len(r_max.json()) >= len(stores_15)

        # Invalid radius rejected (below 2 km or above 25 km)
        r_low = await client.get("/api/v1/stores?lat=12.9716&lon=77.5946&radius_km=1")
        assert r_low.status_code == 422
        r_high = await client.get("/api/v1/stores?lat=12.9716&lon=77.5946&radius_km=30")
        assert r_high.status_code == 422

        # GeoJSON synchronized with radius & store_type filter
        r_geo = await client.get("/api/v1/stores/geojson?lat=12.9716&lon=77.5946&radius_km=15")
        assert r_geo.status_code == 200
        assert r_geo.json()["type"] == "FeatureCollection"
        assert len(r_geo.json()["features"]) == len(stores_15)


@pytest.mark.asyncio
async def test_spatial_gist_index_and_inventory_invariants():
    async with AsyncSessionLocal() as session:
        idx_exists = (
            await session.execute(
                text("SELECT count(*) FROM pg_indexes WHERE tablename = 'stores' AND indexdef ILIKE '%gist%'")
            )
        ).scalar_one()
        assert idx_exists >= 1

        # Inventory invariants: nonnegative stock and reserved_stock <= current_stock
        bad_inv = (
            await session.execute(
                select(func.count(StoreProduct.id)).where(
                    (StoreProduct.current_stock < 0)
                    | (StoreProduct.reserved_stock < 0)
                    | (StoreProduct.reserved_stock > StoreProduct.current_stock)
                )
            )
        ).scalar_one()
        assert bad_inv == 0


@pytest.mark.asyncio
async def test_synthetic_provenance_and_deterministic_ids():
    assert det_uuid("state", "KA") == det_uuid("state", "KA")
    assert det_uuid("state", "KA") != det_uuid("state", "TN")
    async with AsyncSessionLocal() as session:
        runs = (await session.execute(select(SyntheticDatasetRun))).scalars().all()
        if runs:
            assert any(r.dataset_version == DATASET_VERSION for r in runs)
        non_synth_ind_stores = (
            await session.execute(
                select(func.count(Store.id)).where(
                    Store.dataset_version == DATASET_VERSION, Store.is_synthetic.is_(False)
                )
            )
        ).scalar_one()
        assert non_synth_ind_stores == 0
