"""Phase 2 Verification Tests: Spark Batch, Structured Streaming, Tier Isolation, M5 Isolation & Reconciliation."""
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from app.lakehouse.storage import GOLD_BUCKET, SILVER_BUCKET, list_medallion_objects, read_all_parquet_in_prefix
from app.main import app
from app.ml.features import F0_FEATURES, F0_PLUS_FEATURES, F1_FEATURES, F2_FEATURES, F3_FEATURES

M5_DIR = Path("/data/raw/m5")


@pytest.mark.asyncio
async def test_observability_includes_spark_and_reconciliation():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        status_resp = await client.get("/api/v1/observability/status")
        assert status_resp.status_code == 200
        data = status_resp.json()
        assert "spark" in data
        assert data["spark"]["engine"] == "apache-spark-4.3.0"
        assert data["spark"]["streaming_consumer_group"] == "stockali-spark-streaming"
        assert data["spark"]["recent_runs_count"] >= 1

        recon_resp = await client.get("/api/v1/observability/spark/reconciliation")
        assert recon_resp.status_code == 200
        recon = recon_resp.json()
        sales_rec = recon["sales_reconciliation"]
        assert sales_rec["available"] is True
        assert sales_rec["units_match"] is True
        assert sales_rec["revenue_match"] is True
        assert sales_rec["null_key_count"] == 0

        ev_rec = recon["events_reconciliation"]
        assert ev_rec["available"] is True
        assert ev_rec["spark_duplicates"] == 0
        assert ev_rec["spark_null_event_ids"] == 0
        assert recon["spark_streaming_silver_objects"] >= 1
        assert recon["spark_ml_feature_objects"] >= 5
        if M5_DIR.exists():
            assert recon["spark_m5_benchmark_objects"] >= 2


def test_spark_ml_features_strict_tier_isolation():
    tier_checks = [
        ("F0", set(F0_FEATURES), set(F3_FEATURES) - set(F0_FEATURES)),
        ("F0_plus", set(F0_PLUS_FEATURES), set(F3_FEATURES) - set(F0_PLUS_FEATURES)),
        ("F1", set(F1_FEATURES), set(F3_FEATURES) - set(F1_FEATURES)),
        ("F2", set(F2_FEATURES), set(F3_FEATURES) - set(F2_FEATURES)),
        ("F3", set(F3_FEATURES), set()),
    ]
    for slug, expected_subset, forbidden in tier_checks:
        df = read_all_parquet_in_prefix(GOLD_BUCKET, f"spark/ml_features/{slug}/")
        assert not df.empty, f"Spark ML features missing for {slug}"
        cols = set(df.columns)
        # days_since_last_sale is computed in Python pandas helper; Spark computes all window/lag features
        spark_expected = expected_subset - {"days_since_last_sale"}
        missing = spark_expected - cols
        assert not missing, f"Missing expected columns in {slug}: {missing}"
        leaked = cols & forbidden
        assert not leaked, f"Tier isolation violation in {slug}: {leaked}"


@pytest.mark.skipif(not M5_DIR.exists(), reason="M5 archive not mounted at /data/raw/m5")
def test_spark_m5_non_synthetic_isolation():
    df_m5 = read_all_parquet_in_prefix(GOLD_BUCKET, "m5_benchmark/daily_store_category_sales/")
    assert not df_m5.empty, "M5 benchmark Gold Parquet missing"
    assert (df_m5["is_synthetic"] == False).all()  # noqa: E712
    assert (df_m5["dataset_source"] == "kaggle_m5").all()


def test_spark_streaming_isolated_prefix_and_no_duplicates():
    objs = list_medallion_objects(SILVER_BUCKET, prefix="spark-stream/events/")
    assert len(objs) >= 1, "Spark Structured Streaming Silver output missing"
    df_stream = read_all_parquet_in_prefix(SILVER_BUCKET, "spark-stream/events/")
    assert not df_stream.empty
    assert df_stream["event_id"].isna().sum() == 0
    assert df_stream["event_id"].nunique() == len(df_stream)


@pytest.mark.asyncio
async def test_scheduler_status_rbac_and_overlap_protection():
    from app.streaming.scheduler import _scheduler_lock

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Unauthenticated rejected
        r_unauth = await client.post("/api/v1/observability/scheduler/run")
        assert r_unauth.status_code == 401

        # Customer role rejected
        cust_login = await client.post(
            "/api/v1/auth/login",
            data={"username": "customer1", "password": "stockali123"},
        )
        assert cust_login.status_code == 200
        cust_hdr = {"Authorization": f"Bearer {cust_login.json()['access_token']}"}
        r_cust = await client.post("/api/v1/observability/scheduler/run", headers=cust_hdr)
        assert r_cust.status_code == 403

        # Retailer allowed -> executes idempotent cycle (without re-aggregating full medallion to keep test fast)
        ret_login = await client.post(
            "/api/v1/auth/login",
            data={"username": "retailer1", "password": "stockali123"},
        )
        assert ret_login.status_code == 200
        ret_hdr = {"Authorization": f"Bearer {ret_login.json()['access_token']}"}

        r_run = await client.post(
            "/api/v1/observability/scheduler/run?include_medallion=false",
            headers=ret_hdr,
        )
        assert r_run.status_code == 200
        body = r_run.json()
        assert body["status"] == "succeeded"
        assert "run_id" in body

        # Overlap protection when lock is held
        await _scheduler_lock.acquire()
        try:
            r_overlap = await client.post(
                "/api/v1/observability/scheduler/run?include_medallion=false",
                headers=ret_hdr,
            )
            assert r_overlap.status_code == 200
            assert r_overlap.json()["status"] == "skipped_overlap"
        finally:
            _scheduler_lock.release()

        # Observability status includes scheduler metadata
        r_status = await client.get("/api/v1/observability/status")
        assert r_status.status_code == 200
        sched = r_status.json()["scheduler"]
        assert "enabled" in sched
        assert "interval_seconds" in sched
        assert sched["last_status"] == "succeeded"
