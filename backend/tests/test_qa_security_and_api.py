"""QA Security, Authorization, Input Validation, and DB Integrity tests."""
from __future__ import annotations

from datetime import timedelta
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.core.security import create_access_token
from app.main import app
from app.models import Store, User


@pytest.mark.asyncio
async def test_qa_security_jwt_rbac_isolation_and_input_validation():
    async with AsyncSessionLocal() as db:
        ret1 = (await db.execute(select(User).where(User.username == "team_retailer_1"))).scalar_one()
        ret2 = (await db.execute(select(User).where(User.username == "team_retailer_2"))).scalar_one()
        cust1 = (await db.execute(select(User).where(User.username == "team_customer_1"))).scalar_one()
        adm1 = (await db.execute(select(User).where(User.username == "team_admin_1"))).scalar_one()
        ret2_store = (await db.execute(select(Store).where(Store.owner_id == ret2.id).limit(1))).scalar_one()

    ret1_hdr = {"Authorization": f"Bearer {create_access_token({'sub': ret1.username, 'role': ret1.role})}"}
    cust_hdr = {"Authorization": f"Bearer {create_access_token({'sub': cust1.username, 'role': cust1.role})}"}
    adm_hdr = {"Authorization": f"Bearer {create_access_token({'sub': adm1.username, 'role': adm1.role})}"}
    expired_hdr = {
        "Authorization": f"Bearer {create_access_token({'sub': adm1.username, 'role': adm1.role}, expires_delta=timedelta(minutes=-5))}"
    }
    bad_hdr = {"Authorization": "Bearer invalid.jwt.token"}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # 1. Invalid & expired JWT rejected
        assert (await client.get("/api/v1/retailer/stores", headers=bad_hdr)).status_code == 401
        assert (await client.get("/api/v1/retailer/stores", headers=expired_hdr)).status_code == 401

        # 2. Role escalation blocked
        esc = await client.post(
            "/api/v1/auth/register",
            json={"username": "qa_evil_admin", "password": "StrongPassword123!", "role": "admin"},
        )
        assert esc.status_code == 403

        # 3. Customer -> Retailer/Admin blocked
        assert (await client.get("/api/v1/retailer/stores", headers=cust_hdr)).status_code == 403
        assert (await client.get("/api/v1/admin/audit-logs", headers=cust_hdr)).status_code == 403

        # 4. Retailer-to-retailer cross-tenant isolation
        assert (await client.get(f"/api/v1/inventory/{ret2_store.id}", headers=ret1_hdr)).status_code == 403
        assert (await client.get("/api/v1/admin/audit-logs", headers=ret1_hdr)).status_code == 403

        # 5. Admin access succeeds & sensitive fields never exposed
        me_res = await client.get("/api/v1/auth/me", headers=adm_hdr)
        assert me_res.status_code == 200
        assert "hashed_password" not in me_res.json()

        # 6. Malformed geospatial radius rejected (422)
        assert (await client.get("/api/v1/stores?lat=12.97&lon=77.59&radius_km=999")).status_code == 422
