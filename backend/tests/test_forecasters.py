"""Unit tests for STOCKALI forecasters and strict signal-tier isolation."""
import numpy as np
import pandas as pd
import pytest

from app.ml.features import build_features_for_series, get_tier_features
from app.ml.forecasters import (
    CrostonForecaster,
    LightGBMForecaster,
    SBAForecaster,
    SeasonalNaiveForecaster,
    XGBoostForecaster,
)


def _make_sample_panel(n_days: int = 90) -> pd.DataFrame:
    rng = np.random.default_rng(42)
    dates = pd.date_range("2026-01-01", periods=n_days, freq="D")
    units = rng.poisson(8, n_days)
    df = pd.DataFrame(
        {
            "date": dates,
            "units_sold": units,
            "price": np.full(n_days, 100.0),
            "is_promo": rng.random(n_days) < 0.1,
            "closing_stock": rng.integers(0, 30, n_days),
            "stock_out_flag": rng.random(n_days) < 0.15,
            "views": rng.poisson(25, n_days),
            "searches": rng.poisson(10, n_days),
            "oos_searches": rng.poisson(2, n_days),
            "notify_me": rng.poisson(1, n_days),
            "unique_sessions": rng.poisson(12, n_days),
            "unavailable_pickup": rng.poisson(1, n_days),
        }
    )
    return build_features_for_series(df)


def test_univariate_baselines_non_negative_and_length():
    y = np.array([5, 0, 3, 0, 0, 7, 2, 4, 0, 1, 6, 0, 2, 8], dtype=float)
    for cls in (SeasonalNaiveForecaster, CrostonForecaster, SBAForecaster):
        model = cls().fit(y)
        preds = model.predict(horizon=7)
        assert len(preds) == 7
        assert np.all(preds >= 0.0)


def test_xgboost_and_lgbm_reproducibility():
    df = _make_sample_panel(90)
    cols = get_tier_features("F2") + ["units_sold"]
    train = df.iloc[:75][cols]
    test = df.iloc[75:][get_tier_features("F2")]

    for cls in (XGBoostForecaster, LightGBMForecaster):
        m1 = cls(tier="F2", random_state=42).fit(train)
        m2 = cls(tier="F2", random_state=42).fit(train)
        p1 = m1.predict(test)
        p2 = m2.predict(test)
        np.testing.assert_allclose(p1, p2, rtol=1e-6)
        assert np.all(p1 >= 0.0)


def test_tier_isolation_rejects_higher_tier_features():
    df = _make_sample_panel(60)
    f0_cols = get_tier_features("F0") + ["units_sold"]
    m_f0 = XGBoostForecaster(tier="F0", random_state=42).fit(df.iloc[:45][f0_cols])

    # Passing F2 DataFrame (contains oos_searches_7, notify_me_7, etc.) must raise ValueError
    with pytest.raises(ValueError, match="Tier isolation violation"):
        m_f0.predict(df.iloc[45:])
