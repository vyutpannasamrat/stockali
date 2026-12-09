"""Phase 6 ML, Forecasting, Celery, MinIO, GraphX & Data Quality integration tests."""
from rest_framework.test import APIClient
from core.models import (
    DataLineage,
    DataQualityCheck,
    DeadLetterEvent,
    Forecast,
    ModelExperiment,
    OutboxEvent,
    PipelineRun,
)
from core.tasks import expire_stale_pickups_task, generate_scheduled_notifications_task
from core.views_intel import _s3_client


def _login(client: APIClient, username: str) -> dict:
    res = client.post("/api/v1/auth/login", {"username": username, "password": "stockali123"}, format="json")
    assert res.status_code == 200
    return {"HTTP_AUTHORIZATION": f"Bearer {res.json()['access_token']}"}


def test_phase6_ml_tiers_and_forecast_parity():
    client = APIClient()
    tiers = set(ModelExperiment.objects.values_list("model_tier", flat=True).distinct())
    assert {"F0", "F0+", "F1", "F2", "F3"}.issubset(tiers)
    assert Forecast.objects.count() >= 5000

    comp = client.get("/api/v1/forecasts/compare")
    assert comp.status_code == 200
    exps = comp.json()["experiments"]
    assert len(exps) == ModelExperiment.objects.count()
    assert all(e["is_synthetic"] is True for e in exps)

    perf = client.get("/api/v1/forecasts/models/performance")
    assert perf.status_code == 200
    assert len(perf.json()) == ModelExperiment.objects.count()


def test_phase6_celery_tasks_and_observability():
    exp_res = expire_stale_pickups_task()
    assert "expired_count" in exp_res and "released_units" in exp_res

    notif_res = generate_scheduled_notifications_task()
    assert "low_stock_skus" in notif_res

    assert PipelineRun.objects.count() >= 10
    assert DataQualityCheck.objects.filter(passed=True).count() >= 10
    assert DataLineage.objects.count() >= 10
    assert OutboxEvent.objects.filter(status="published").count() >= 1
    assert DeadLetterEvent.objects.count() >= 1


def test_phase6_minio_and_graphx_parquet_artifacts():
    s3 = _s3_client()
    bucket_names = {b["Name"] for b in s3.list_buckets().get("Buckets", [])}
    assert {"stockali-bronze", "stockali-silver", "stockali-gold"}.issubset(bucket_names)

    client = APIClient()
    r_hdr = _login(client, "retailer1")
    runs = client.get("/api/v1/graphs/runs", **r_hdr)
    assert runs.status_code == 200
    assert runs.json()["total"] >= 1

    summary = client.get("/api/v1/graphs/store-product/summary", **r_hdr)
    assert summary.status_code == 200
    sub = client.get("/api/v1/graphs/store-product/subgraph", **r_hdr)
    assert sub.status_code == 200
    assert sub.json()["total_vertices"] >= 1
