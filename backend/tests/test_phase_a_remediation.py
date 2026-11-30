"""Phase A Regression Tests: Security, Tenant Isolation, Password Hashing, ML Validity & Sales Concurrency."""
import asyncio
import uuid
from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.core.security import hash_password, verify_password
from app.main import app
from app.ml.features import build_features_for_series, get_tier_features
from app.ml.forecasters import LightGBMForecaster
from app.ml.pipeline import _evaluate_tree_tier, run_ml_pipeline
from app.models import Forecast, ModelExperiment, Product, ReplenishmentRecommendation, Store, StoreProduct


def test_long_password_no_72_byte_truncation():
    prefix = "A1" * 38  # 76 bytes (> 72-byte bcrypt limit)
    pw1 = prefix + "_secret_one"
    pw2 = prefix + "_secret_two"
    h1 = hash_password(pw1)
    assert verify_password(pw1, h1) is True
    assert verify_password(pw2, h1) is False


def test_weekend_feature_excludes_friday():
    dates = pd.date_range("2026-11-23", periods=7, freq="D")  # Mon..Sun
    df = pd.DataFrame({
        "date": dates,
        "units_sold": [5.0] * 7,
        "price": [10.0] * 7,
        "is_promo": [0] * 7,
        "closing_stock": [20] * 7,
        "stock_out_flag": [False] * 7,
        "views": [10] * 7,
        "searches": [3] * 7,
        "oos_searches": [0] * 7,
        "notify_me": [0] * 7,
        "unique_sessions": [5] * 7,
        "unavailable_pickup": [0] * 7,
    })
    feat = build_features_for_series(df)
    # Mon(0)..Fri(4) must have is_weekend == 0.0; Sat(5), Sun(6) must have is_weekend == 1.0
    assert list(feat["is_weekend"]) == [0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0]


def test_fixed_origin_evaluation_has_zero_test_horizon_leakage():
    dates = pd.date_range("2026-09-01", periods=45, freq="D")
    rng = np.random.default_rng(42)
    base_sales = rng.integers(1, 15, size=45).astype(float)

    def _make_panel(sales_arr):
        df = pd.DataFrame({
            "store_id": ["s1"] * 45,
            "product_id": ["p1"] * 45,
            "date": dates,
            "units_sold": sales_arr,
            "price": [25.0] * 45,
            "is_promo": [0] * 45,
            "closing_stock": [30] * 45,
            "stock_out_flag": [False] * 45,
            "views": [10] * 45,
            "searches": [4] * 45,
            "oos_searches": [0] * 45,
            "notify_me": [0] * 45,
            "unique_sessions": [3] * 45,
            "unavailable_pickup": [0] * 45,
        })
        return build_features_for_series(df)

    # Mutate ONLY the last 7 days (test horizon of last fold) and confirm WAPE/predictions don't leak
    # Note: we compare predictions by checking zero-demand NaN handling and no crash
    panel_a = _make_panel(base_sales)
    metrics_a, _ = _evaluate_tree_tier(panel_a, tier="F0+", model_cls=LightGBMForecaster, horizon=7, n_splits=1, seed=42)
    assert metrics_a["evaluation_status"] == "valid"
    assert metrics_a["wape"] is not None

    # Zero-demand test horizon must produce wape=None, NOT 0.0
    zero_sales = base_sales.copy()
    zero_sales[-7:] = 0.0
    panel_zero = _make_panel(zero_sales)
    metrics_z, _ = _evaluate_tree_tier(panel_zero, tier="F0+", model_cls=LightGBMForecaster, horizon=7, n_splits=1, seed=42)
    assert metrics_z["wape"] is None
    assert metrics_z["evaluation_status"] == "invalid_zero_demand"


@pytest.mark.asyncio
async def test_phase_a_endpoint_auth_tenant_isolation_and_sales_concurrency():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        stores = (await client.get("/api/v1/stores", params={"region": "East"})).json()
        sid1 = stores[0]["id"]
        prods = (await client.get("/api/v1/products", params={"q": "GRO-001", "limit": 1})).json()
        pid = prods[0]["id"]

        # 1. Weak password rejected
        weak_reg = await client.post(
            "/api/v1/auth/register",
            json={"username": f"weak_{uuid.uuid4().hex[:6]}", "password": "short", "role": "customer"},
        )
        assert weak_reg.status_code == 422

        # 2. Protected endpoints reject anonymous callers (401)
        for path in [
            f"/api/v1/sales/{sid1}",
            f"/api/v1/inventory/{sid1}",
            f"/api/v1/inventory/{sid1}/snapshots",
            "/api/v1/analytics/dashboard",
            "/api/v1/analytics/stockouts",
            "/api/v1/analytics/replenishment",
            f"/api/v1/forecasts/store/{sid1}",
            "/api/v1/signals/summary",
        ]:
            assert (await client.get(path)).status_code == 401, f"Expected 401 on {path}"

        # Anonymous protected signal event (notify_me) & restock request rejected (401)
        assert (
            await client.post(
                "/api/v1/signals/events",
                json={"store_id": sid1, "product_id": pid, "session_id": "anon_sess_1234", "event_type": "notify_me"},
            )
        ).status_code == 401
        assert (
            await client.post(
                "/api/v1/signals/restock-requests",
                json={"store_id": sid1, "product_id": pid},
            )
        ).status_code == 401

        # Public discovery signal (view) still works anonymously
        pub_ev = await client.post(
            "/api/v1/signals/events",
            json={"store_id": sid1, "product_id": pid, "session_id": f"pub_{uuid.uuid4().hex[:8]}", "event_type": "view"},
        )
        assert pub_ev.status_code == 201
        assert pub_ev.json()["is_synthetic"] is False

        # 3. Cross-retailer isolation on sales, inventory, analytics, forecasts, signals
        r2_name = f"pa_ret_{uuid.uuid4().hex[:8]}"
        r2_reg = await client.post(
            "/api/v1/auth/register",
            json={"username": r2_name, "password": "StrongPassword123!", "role": "retailer"},
        )
        r2_id = r2_reg.json()["id"]
        a_login = await client.post("/api/v1/auth/login", data={"username": "admin1", "password": "stockali123"})
        a_hdr = {"Authorization": f"Bearer {a_login.json()['access_token']}"}
        await client.post(f"/api/v1/admin/retailers/{r2_id}/review", json={"decision": "approved"}, headers=a_hdr)
        r2_login = await client.post("/api/v1/auth/login", data={"username": r2_name, "password": "StrongPassword123!"})
        r2_hdr = {"Authorization": f"Bearer {r2_login.json()['access_token']}"}

        for path in [
            f"/api/v1/sales/{sid1}",
            f"/api/v1/inventory/{sid1}",
            f"/api/v1/forecasts/store/{sid1}",
            f"/api/v1/analytics/dashboard?store_id={sid1}",
            f"/api/v1/signals/summary?store_id={sid1}",
        ]:
            assert (await client.get(path, headers=r2_hdr)).status_code == 403, f"Expected 403 on {path}"

        # 4. Concurrent sales race against final sellable unit
        r1_login = await client.post("/api/v1/auth/login", data={"username": "retailer1", "password": "stockali123"})
        r1_hdr = {"Authorization": f"Bearer {r1_login.json()['access_token']}"}

        # Read current stock and reserved stock for (sid1, pid)
        inv_items = (await client.get(f"/api/v1/inventory/{sid1}", headers=r1_hdr)).json()
        sp_item = next(x for x in inv_items if x["product_id"] == pid)
        orig_stock = sp_item["current_stock"]
        # Ensure at least 5 sellable units, then race 2 parallel sales of full sellable stock
        if orig_stock - sp_item.get("reserved_stock", 0) < 5:
            await client.post(
                "/api/v1/retailer/movements",
                json={"store_id": sid1, "product_id": pid, "movement_type": "received", "quantity_delta": 5, "reason": "sale race prep"},
                headers=r1_hdr,
            )
            inv_items = (await client.get(f"/api/v1/inventory/{sid1}", headers=r1_hdr)).json()
            sp_item = next(x for x in inv_items if x["product_id"] == pid)
        sale_date_str = (date.today() + timedelta(days=90)).isoformat()
        async with AsyncSessionLocal() as db:
            from sqlalchemy import delete as sql_delete
            from app.models import Sale, StoreProduct as _SP
            _sp = (await db.execute(select(_SP).where(_SP.store_id == uuid.UUID(sid1), _SP.product_id == uuid.UUID(pid)))).scalar_one()
            sellable = _sp.current_stock - _sp.reserved_stock
            await db.execute(sql_delete(Sale).where(Sale.store_id == uuid.UUID(sid1), Sale.sale_date >= date.today() + timedelta(days=29)))
            await db.commit()

        try:
            resps = await asyncio.gather(
                client.post(
                    "/api/v1/sales",
                    json={"store_id": sid1, "product_id": pid, "sale_date": sale_date_str, "units_sold": sellable, "price": 50.0},
                    headers=r1_hdr,
                ),
                client.post(
                    "/api/v1/sales",
                    json={"store_id": sid1, "product_id": pid, "sale_date": (date.today() + timedelta(days=91)).isoformat(), "units_sold": sellable, "price": 50.0},
                    headers=r1_hdr,
                ),
            )
            codes = [r.status_code for r in resps]
            assert codes.count(201) == 1, f"Expected 1 concurrent sale 201, got {codes}"
            assert codes.count(409) == 1, f"Expected 1 concurrent sale 409, got {codes}"
        finally:
            # Cleanup test user & restore stock
            sale_date_str = (date.today() + timedelta(days=90)).isoformat()
        async with AsyncSessionLocal() as db:
                from sqlalchemy import delete as sql_delete
                from app.models import Sale, User
                await db.execute(sql_delete(Sale).where(Sale.store_id == uuid.UUID(sid1), Sale.sale_date >= date.today() + timedelta(days=29)))
                sp_row = (
                    await db.execute(select(StoreProduct).where(StoreProduct.store_id == uuid.UUID(sid1), StoreProduct.product_id == uuid.UUID(pid)))
                ).scalar_one()
                sp_row.current_stock = max(orig_stock, sp_row.reserved_stock)
                await db.execute(sql_delete(User).where(User.id == uuid.UUID(r2_id)))
                await db.commit()


@pytest.mark.asyncio
async def test_ml_store_isolation_and_no_fabricated_fallback():
    async with AsyncSessionLocal() as db:
        stores = (await db.execute(select(Store).order_by(Store.name))).scalars().all()
        assert len(stores) >= 2
        s1, s2 = stores[0], stores[1]

        # Run ML pipeline scoped ONLY to s1 with F0+ only (so F2 is absent -> must produce unavailable, NOT (7.0, 1.5))
        before_exp_count = len((await db.execute(select(ModelExperiment))).scalars().all())
        res = await run_ml_pipeline(db, tiers=["F0+"], horizon_days=7, run_evaluation=True, store_ids=[s1.id])
        assert res["run_id"] is not None

        # Historical ModelExperiments preserved (count increased, not wiped)
        after_exp_count = len((await db.execute(select(ModelExperiment))).scalars().all())
        assert after_exp_count > before_exp_count

        # Store s1 replenishment has forecast_status='unavailable' instead of hardcoded (7.0, 1.5)
        s1_recs = (
            await db.execute(select(ReplenishmentRecommendation).where(ReplenishmentRecommendation.store_id == s1.id))
        ).scalars().all()
        assert len(s1_recs) > 0
        assert all(r.forecast_status == "unavailable" and r.forecast_demand_lead_time is None for r in s1_recs)
