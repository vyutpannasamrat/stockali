"""
Evaluation Metrics & Rolling-Origin Cross-Validation for STOCKALI.

Implements:
- rolling_origin_splits (strictly temporal, no leakage)
- wape (Weighted Absolute Percentage Error)
- mase (Mean Absolute Scaled Error)
- relative_wape_improvement
- bootstrap_wape_ci (95% confidence interval)
"""
from typing import Iterator

import numpy as np
import pandas as pd


def rolling_origin_splits(
    dates: pd.Series | pd.DatetimeIndex,
    n_splits: int = 4,
    horizon: int = 7,
    gap: int = 0,
) -> Iterator[tuple[np.ndarray, np.ndarray]]:
    """
    Generate (train_mask, test_mask) boolean arrays over sorted unique dates.
    Guarantees max(train_date) < min(test_date) with an optional gap.
    """
    unique_dates = np.sort(pd.to_datetime(dates).unique())
    n = len(unique_dates)
    min_train = n - (n_splits * horizon) - gap
    if min_train < 28:
        # Adjust splits if series is shorter
        n_splits = max(1, (n - 28 - gap) // horizon)
        min_train = n - (n_splits * horizon) - gap

    if min_train <= 0 or n_splits <= 0:
        raise ValueError(f"Insufficient date history ({n} days) for rolling-origin splits.")

    dt_series = pd.to_datetime(dates).values
    for i in range(n_splits):
        train_end_idx = min_train + i * horizon
        test_start_idx = train_end_idx + gap
        test_end_idx = test_start_idx + horizon
        if test_end_idx > n:
            break

        train_cutoff = unique_dates[train_end_idx - 1]
        test_start = unique_dates[test_start_idx]
        test_end = unique_dates[test_end_idx - 1]

        train_mask = dt_series <= train_cutoff
        test_mask = (dt_series >= test_start) & (dt_series <= test_end)
        yield train_mask, test_mask


def wape(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    """
    Weighted Absolute Percentage Error (%). Lower is better.
    Returns NaN if sum(y_true) == 0.
    """
    yt = np.asarray(y_true, dtype=float)
    yp = np.asarray(y_pred, dtype=float)
    denom = np.sum(np.abs(yt))
    if denom == 0:
        return float("nan")
    return float(np.sum(np.abs(yt - yp)) / denom * 100.0)


def mase(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    y_train: np.ndarray,
    seasonality: int = 7,
) -> float:
    """
    Mean Absolute Scaled Error relative to in-sample seasonal naive.
    < 1.0 indicates better than seasonal naive baseline.
    """
    yt = np.asarray(y_true, dtype=float)
    yp = np.asarray(y_pred, dtype=float)
    ytr = np.asarray(y_train, dtype=float)

    if len(ytr) <= seasonality:
        diffs = np.abs(np.diff(ytr))
    else:
        diffs = np.abs(ytr[seasonality:] - ytr[:-seasonality])

    scale = float(np.mean(diffs)) if len(diffs) > 0 else 0.0
    if scale == 0.0:
        return float("nan")
    return float(np.mean(np.abs(yt - yp)) / scale)


def per_series_mase(
    series_triples: list[tuple[np.ndarray, np.ndarray, np.ndarray]],
    seasonality: int = 7,
) -> float:
    """
    Compute MASE per individual (store_id, product_id) series and return the macro mean
    across series with non-zero in-sample seasonal scale. Prevents cross-series boundary
    differences from corrupting the denominator.
    """
    scores = []
    for yt, yp, ytr in series_triples:
        val = mase(yt, yp, ytr, seasonality=seasonality)
        if not np.isnan(val):
            scores.append(val)
    if not scores:
        return float("nan")
    return float(np.mean(scores))


def relative_wape_improvement(baseline_wape: float, candidate_wape: float) -> float | None:
    """Percentage reduction in WAPE from baseline (e.g. F0+) to candidate (e.g. F2)."""
    if np.isnan(baseline_wape) or np.isnan(candidate_wape) or baseline_wape == 0:
        return None
    return float((baseline_wape - candidate_wape) / baseline_wape * 100.0)


def bootstrap_wape_ci(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    n_boot: int = 200,
    seed: int = 42,
) -> tuple[float | None, float | None]:
    """Moving-block bootstrap 95% CI for WAPE (default block_size=7 preserves weekly dependence)."""
    return block_bootstrap_wape_ci(y_true, y_pred, block_size=7, n_boot=n_boot, seed=seed)


def block_bootstrap_wape_ci(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    block_size: int = 7,
    n_boot: int = 200,
    seed: int = 42,
) -> tuple[float | None, float | None]:
    """Time-aware moving-block bootstrap 95% confidence interval for WAPE."""
    yt = np.asarray(y_true, dtype=float)
    yp = np.asarray(y_pred, dtype=float)
    n = len(yt)
    if n < 10 or np.sum(np.abs(yt)) == 0:
        return None, None

    b = max(1, min(block_size, n))
    n_blocks = max(1, (n + b - 1) // b)
    max_start = max(1, n - b + 1)
    rng = np.random.default_rng(seed)
    scores = []
    for _ in range(n_boot):
        starts = rng.integers(0, max_start, size=n_blocks)
        idx = np.concatenate([np.arange(s, s + b) for s in starts])[:n]
        val = wape(yt[idx], yp[idx])
        if not np.isnan(val):
            scores.append(val)
    if not scores:
        return None, None
    return float(np.percentile(scores, 2.5)), float(np.percentile(scores, 97.5))
