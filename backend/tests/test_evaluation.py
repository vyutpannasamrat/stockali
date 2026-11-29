"""Unit tests for rolling-origin CV, WAPE, MASE, and bootstrap CI."""
import math

import numpy as np
import pandas as pd
import pytest

from app.ml.evaluation import (
    bootstrap_wape_ci,
    mase,
    relative_wape_improvement,
    rolling_origin_splits,
    wape,
)


def test_rolling_origin_no_leakage():
    dates = pd.date_range("2026-01-01", periods=100, freq="D")
    splits = list(rolling_origin_splits(dates, n_splits=4, horizon=7, gap=0))
    assert len(splits) == 4
    for train_mask, test_mask in splits:
        assert not np.any(train_mask & test_mask)
        max_train = dates[train_mask].max()
        min_test = dates[test_mask].min()
        assert max_train < min_test
        assert int(test_mask.sum()) == 7


def test_wape_values():
    yt = np.array([10.0, 20.0, 30.0])
    yp = np.array([10.0, 20.0, 30.0])
    assert wape(yt, yp) == 0.0
    assert math.isnan(wape(np.zeros(3), yp))
    assert wape(yt, np.array([13.0, 17.0, 30.0])) == pytest.approx(10.0)


def test_mase_values():
    y_train = np.array([10, 12, 11, 13, 14, 15, 16, 11, 13, 12, 14, 15, 16, 17], dtype=float)
    y_true = np.array([12, 14, 13, 15, 16, 17, 18], dtype=float)
    assert mase(y_true, y_true, y_train, seasonality=7) == 0.0
    assert mase(y_true, np.zeros(7), y_train, seasonality=7) > 1.0


def test_relative_improvement_and_bootstrap_ci():
    imp = relative_wape_improvement(20.0, 16.0)
    assert imp == pytest.approx(20.0)
    ci_l, ci_u = bootstrap_wape_ci(np.arange(1, 31, dtype=float), np.arange(1, 31, dtype=float) * 0.9)
    assert ci_l is not None and ci_u is not None and ci_l <= ci_u
