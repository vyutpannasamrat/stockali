"""Phase C Regression Tests: Per-Series MASE, Block Bootstrap CI, Scheduler Observability & Spark Partitioning."""
import math
from pathlib import Path

import numpy as np

from app.ml.evaluation import block_bootstrap_wape_ci, per_series_mase
from app.streaming.scheduler import get_scheduler_status


def test_per_series_mase_avoids_cross_series_boundary_leakage():
    # Series 1: constant 10 -> in-sample seasonal scale is 0 (NaN -> skipped)
    # Series 2: 7-day cycle with seasonal diff = 1.0, perfect forecast -> MASE = 0.0
    s1_tr = np.full(14, 10.0)
    s1_te = np.full(7, 10.0)
    s2_tr = np.array([1, 2, 3, 4, 5, 6, 7, 2, 3, 4, 5, 6, 7, 8], dtype=float)
    s2_te = np.array([2, 3, 4, 5, 6, 7, 8], dtype=float)

    val = per_series_mase([(s1_te, s1_te, s1_tr), (s2_te, s2_te, s2_tr)], seasonality=7)
    assert val == 0.0

    # All-constant series -> NaN (never 0.0 or 1.0)
    assert math.isnan(per_series_mase([(s1_te, s1_te, s1_tr)], seasonality=7))


def test_block_bootstrap_wape_ci_reproducible():
    yt = np.array([10, 12, 11, 13, 14, 15, 16, 11, 13, 12, 14, 15, 16, 17, 12, 14, 13, 15, 16, 17, 18], dtype=float)
    yp = yt * 0.9
    c1 = block_bootstrap_wape_ci(yt, yp, block_size=7, n_boot=100, seed=42)
    c2 = block_bootstrap_wape_ci(yt, yp, block_size=7, n_boot=100, seed=42)
    assert c1 == c2
    assert c1[0] is not None and c1[1] is not None and c1[0] <= c1[1]


def test_scheduler_status_exposes_observability_fields():
    st = get_scheduler_status()
    assert st["enabled"] is False
    assert st["lock_scope"] == "process_local_single_worker"
    for key in ("last_success_at", "last_failure_at", "last_error", "last_duration_ms"):
        assert key in st


def test_spark_common_enforces_dynamic_partition_overwrite():
    common_path = Path(__file__).resolve().parents[2] / "spark" / "jobs" / "common.py"
    if not common_path.exists():
        # Inside Docker container, spark/ is mounted on host; check via relative if present
        return
    src = common_path.read_text(encoding="utf-8")
    assert "spark.sql.sources.partitionOverwriteMode" in src
    assert '"dynamic"' in src
