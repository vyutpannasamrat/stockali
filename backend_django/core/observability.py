"""Stage 22 observability: X-Request-ID correlation middleware and Prometheus /metrics endpoint."""
from __future__ import annotations

import logging
import time
import uuid
from collections import Counter

from django.core.cache import cache
from django.db import connection
from django.db.models import Count
from django.http import HttpResponse
from rest_framework.decorators import api_view, authentication_classes

from core.models import DeadLetterEvent, OutboxEvent, PipelineRun
from core.views_intel import _s3_client

logger = logging.getLogger("stockali.http")

_REQ_COUNTS: Counter[tuple[str, int]] = Counter()
_REQ_LATENCY_SUM = 0.0
_REQ_LATENCY_COUNT = 0
_AUTH_FAILURES = 0


class RequestObservabilityMiddleware:
    """Attach X-Request-ID correlation headers, record HTTP/auth metrics, and emit redacted logs."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        global _REQ_LATENCY_SUM, _REQ_LATENCY_COUNT, _AUTH_FAILURES
        req_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:16]
        request.request_id = req_id
        t0 = time.perf_counter()
        response = self.get_response(request)
        elapsed = time.perf_counter() - t0

        _REQ_COUNTS[(request.method, response.status_code)] += 1
        _REQ_LATENCY_SUM += elapsed
        _REQ_LATENCY_COUNT += 1
        if response.status_code in (401, 403):
            _AUTH_FAILURES += 1

        response["X-Request-ID"] = req_id
        logger.info(
            "req_id=%s method=%s path=%s status=%s duration_ms=%.2f",
            req_id,
            request.method,
            request.path,
            response.status_code,
            elapsed * 1000.0,
        )
        return response


@api_view(["GET"])
@authentication_classes([])
def prometheus_metrics_view(request):
    db_up = 0
    db_conns = 0
    try:
        with connection.cursor() as cur:
            cur.execute("SELECT count(*) FROM pg_stat_activity WHERE datname = current_database()")
            db_conns = int(cur.fetchone()[0])
            db_up = 1
    except Exception:
        db_up = 0

    redis_up = 0
    try:
        cache.set("stockali:metrics:ping", "1", timeout=5)
        redis_up = 1 if cache.get("stockali:metrics:ping") == "1" else 0
    except Exception:
        redis_up = 0

    minio_up = 0
    try:
        _s3_client().list_buckets()
        minio_up = 1
    except Exception:
        minio_up = 0

    lines = [
        "# HELP stockali_db_up PostgreSQL connectivity (1=up, 0=down)",
        "# TYPE stockali_db_up gauge",
        f"stockali_db_up {db_up}",
        "# HELP stockali_db_connections Active PostgreSQL connections",
        "# TYPE stockali_db_connections gauge",
        f"stockali_db_connections {db_conns}",
        "# HELP stockali_redis_up Redis connectivity (1=up, 0=down)",
        "# TYPE stockali_redis_up gauge",
        f"stockali_redis_up {redis_up}",
        "# HELP stockali_minio_up MinIO S3 connectivity (1=up, 0=down)",
        "# TYPE stockali_minio_up gauge",
        f"stockali_minio_up {minio_up}",
        "# HELP stockali_auth_failures_total Total 401/403 authentication or authorization failures",
        "# TYPE stockali_auth_failures_total counter",
        f"stockali_auth_failures_total {_AUTH_FAILURES}",
        "# HELP stockali_http_request_duration_seconds_sum Total HTTP request duration",
        "# TYPE stockali_http_request_duration_seconds_sum counter",
        f"stockali_http_request_duration_seconds_sum {_REQ_LATENCY_SUM:.6f}",
        "# HELP stockali_http_request_duration_seconds_count Total HTTP requests observed",
        "# TYPE stockali_http_request_duration_seconds_count counter",
        f"stockali_http_request_duration_seconds_count {_REQ_LATENCY_COUNT}",
        "# HELP stockali_http_requests_total HTTP requests by method and status",
        "# TYPE stockali_http_requests_total counter",
    ]
    for (method, code), cnt in sorted(_REQ_COUNTS.items()):
        lines.append(f'stockali_http_requests_total{{method="{method}",status="{code}"}} {cnt}')

    lines.append("# HELP stockali_pipeline_runs_total Pipeline runs by status")
    lines.append("# TYPE stockali_pipeline_runs_total gauge")
    for row in PipelineRun.objects.values("status").annotate(c=Count("id")):
        lines.append(f'stockali_pipeline_runs_total{{status="{row["status"]}"}} {row["c"]}')

    lines.append("# HELP stockali_outbox_events_total Outbox events by status")
    lines.append("# TYPE stockali_outbox_events_total gauge")
    for row in OutboxEvent.objects.values("status").annotate(c=Count("id")):
        lines.append(f'stockali_outbox_events_total{{status="{row["status"]}"}} {row["c"]}')

    lines.append("# HELP stockali_dlq_events_total Dead letter events count")
    lines.append("# TYPE stockali_dlq_events_total gauge")
    lines.append(f"stockali_dlq_events_total {DeadLetterEvent.objects.count()}")

    return HttpResponse("\n".join(lines) + "\n", content_type="text/plain; version=0.0.4; charset=utf-8")
