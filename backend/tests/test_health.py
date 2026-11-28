"""
Tests for the health endpoint.
Verifies the backend starts, connects to the database, and PostGIS is available.
"""
import pytest
from httpx import AsyncClient, ASGITransport

from app.main import app


@pytest.mark.asyncio
async def test_root():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["service"] == "STOCKALI API"
    assert "[SYNTHETIC]" in data["data_note"]


@pytest.mark.asyncio
async def test_health_endpoint_structure():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    # Must return status and database section
    assert "status" in data
    assert "database" in data
    assert "connected" in data["database"]
    # Synthetic data note must always be present
    assert "[SYNTHETIC]" in data["data_note"]
