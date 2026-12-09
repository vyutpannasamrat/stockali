"""Stage 22 observability tests: Prometheus /metrics endpoint & X-Request-ID correlation header."""
from rest_framework.test import APIClient


def test_stage22_request_id_and_prometheus_metrics():
    client = APIClient()
    h = client.get("/api/v1/health", HTTP_X_REQUEST_ID="stage22-trace-001")
    assert h.status_code == 200
    assert h["X-Request-ID"] == "stage22-trace-001"

    m = client.get("/metrics")
    assert m.status_code == 200
    body = m.content.decode("utf-8")
    assert "stockali_db_up 1" in body
    assert "stockali_redis_up 1" in body
    assert "stockali_minio_up 1" in body
    assert "stockali_http_requests_total" in body
    assert "stockali_pipeline_runs_total" in body
    assert "stockali_outbox_events_total" in body
    assert "stockali_dlq_events_total" in body
