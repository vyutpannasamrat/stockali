"""
Feature Engineering for STOCKALI Signal Tiers (F0, F0+, F1, F2, F3).

CRITICAL RESEARCH INTEGRITY:
- Every lag and rolling feature uses .shift(1) or .shift(k) with k >= 1 so that
  NO information from day t or future days (t+1, ...) leaks into features for day t.
- Each tier exposes an explicit, disjoint incremental feature list.
- Higher-tier columns are strictly forbidden in lower-tier training runs.
"""
from typing import Sequence

import numpy as np
import pandas as pd

SIGNAL_TIERS = ("F0", "F0+", "F1", "F2", "F3")

F0_FEATURES = [
    "sales_lag_1",
    "sales_lag_7",
    "sales_lag_14",
    "sales_lag_28",
    "sales_roll_mean_7",
    "sales_roll_mean_14",
    "sales_roll_mean_28",
    "sales_roll_std_7",
    "sales_roll_std_28",
    "nonzero_days_7",
    "nonzero_days_28",
    "days_since_last_sale",
    "price",
    "is_promo",
    "day_of_week",
    "is_weekend",
    "month",
]

F0_PLUS_FEATURES = F0_FEATURES + [
    "closing_stock_lag_1",
    "stockout_days_7",
    "stockout_days_28",
    "stock_to_sales_ratio",
    "inventory_available_lag_1",
]

F1_FEATURES = F0_PLUS_FEATURES + [
    "views_norm_7",
    "views_norm_28",
    "searches_norm_7",
    "searches_norm_28",
]

F2_FEATURES = F1_FEATURES + [
    "oos_searches_7",
    "oos_searches_28",
    "notify_me_7",
    "notify_me_28",
    "unique_sessions_7",
    "unique_sessions_28",
]

F3_FEATURES = F2_FEATURES + [
    "unavailable_pickup_7",
    "unavailable_pickup_28",
]

TIER_FEATURE_MAP: dict[str, list[str]] = {
    "F0": F0_FEATURES,
    "F0+": F0_PLUS_FEATURES,
    "F1": F1_FEATURES,
    "F2": F2_FEATURES,
    "F3": F3_FEATURES,
}


def get_tier_features(tier: str) -> list[str]:
    """Return the exact feature list for a signal tier."""
    if tier not in TIER_FEATURE_MAP:
        raise ValueError(f"Unknown signal tier '{tier}'. Must be one of {SIGNAL_TIERS}.")
    return list(TIER_FEATURE_MAP[tier])


def validate_tier_features(tier: str, columns: Sequence[str]) -> None:
    """
    Enforce tier isolation: raise ValueError if any higher-tier feature is present
    or if required features for `tier` are missing.
    """
    allowed = set(get_tier_features(tier))
    all_tier_cols = set(F3_FEATURES)
    present_tier_cols = set(columns) & all_tier_cols

    unexpected = present_tier_cols - allowed
    if unexpected:
        raise ValueError(
            f"Tier isolation violation for '{tier}': unexpected higher-tier features {sorted(unexpected)}"
        )
    missing = allowed - set(columns)
    if missing:
        raise ValueError(
            f"Missing required features for tier '{tier}': {sorted(missing)}"
        )


def _compute_days_since_last_sale(sales: pd.Series) -> pd.Series:
    """Days since last positive sale strictly BEFORE day t."""
    shifted = sales.shift(1).fillna(0)
    days_since = np.zeros(len(shifted), dtype=float)
    counter = 0
    for i, val in enumerate(shifted.values):
        if val > 0:
            counter = 1
        else:
            counter += 1
        days_since[i] = counter
    return pd.Series(days_since, index=sales.index)


def build_features_for_series(df: pd.DataFrame) -> pd.DataFrame:
    """
    Given a single (store_id, product_id) daily DataFrame sorted by `date`,
    compute all leakage-free features for F0 through F3.

    Expected input columns:
      date, units_sold, price, is_promo, closing_stock, stock_out_flag,
      views, searches, oos_searches, notify_me, unique_sessions, unavailable_pickup
    """
    out = df.sort_values("date").copy()
    dt = pd.to_datetime(out["date"])

    # ── F0: Historical sales & calendar/price ────────────────────────────────
    s = out["units_sold"].astype(float)
    s_prev = s.shift(1)

    out["sales_lag_1"] = s.shift(1)
    out["sales_lag_7"] = s.shift(7)
    out["sales_lag_14"] = s.shift(14)
    out["sales_lag_28"] = s.shift(28)

    out["sales_roll_mean_7"] = s_prev.rolling(7, min_periods=1).mean()
    out["sales_roll_mean_14"] = s_prev.rolling(14, min_periods=1).mean()
    out["sales_roll_mean_28"] = s_prev.rolling(28, min_periods=1).mean()

    out["sales_roll_std_7"] = s_prev.rolling(7, min_periods=1).std().fillna(0.0)
    out["sales_roll_std_28"] = s_prev.rolling(28, min_periods=1).std().fillna(0.0)

    nz_prev = (s_prev > 0).astype(float)
    out["nonzero_days_7"] = nz_prev.rolling(7, min_periods=1).sum()
    out["nonzero_days_28"] = nz_prev.rolling(28, min_periods=1).sum()
    out["days_since_last_sale"] = _compute_days_since_last_sale(s)

    out["price"] = out["price"].astype(float)
    out["is_promo"] = out["is_promo"].astype(float)
    out["day_of_week"] = dt.dt.dayofweek.astype(float)
    out["is_weekend"] = (dt.dt.dayofweek >= 5).astype(float)  # Saturday=5, Sunday=6
    out["month"] = dt.dt.month.astype(float)

    # ── F0+: Inventory availability (strictly lagged) ────────────────────────
    inv_prev = out["closing_stock"].astype(float).shift(1)
    oos_prev = out["stock_out_flag"].astype(float).shift(1)

    out["closing_stock_lag_1"] = inv_prev
    out["stockout_days_7"] = oos_prev.rolling(7, min_periods=1).sum()
    out["stockout_days_28"] = oos_prev.rolling(28, min_periods=1).sum()
    out["stock_to_sales_ratio"] = inv_prev / (out["sales_roll_mean_7"].fillna(0.0) + 1e-3)
    out["inventory_available_lag_1"] = (inv_prev > 0).astype(float)

    # ── F1: General customer activity (strictly lagged + normalized) ─────────
    views_prev = out.get("views", pd.Series(0.0, index=out.index)).astype(float).shift(1).fillna(0.0)
    searches_prev = out.get("searches", pd.Series(0.0, index=out.index)).astype(float).shift(1).fillna(0.0)

    v_mean = views_prev.expanding(min_periods=1).mean() + 1e-3
    s_mean = searches_prev.expanding(min_periods=1).mean() + 1e-3

    out["views_norm_7"] = views_prev.rolling(7, min_periods=1).mean() / v_mean
    out["views_norm_28"] = views_prev.rolling(28, min_periods=1).mean() / v_mean
    out["searches_norm_7"] = searches_prev.rolling(7, min_periods=1).mean() / s_mean
    out["searches_norm_28"] = searches_prev.rolling(28, min_periods=1).mean() / s_mean

    # ── F2: Stronger customer signals (OOS searches, notify-me, sessions) ────
    oos_srch_prev = out.get("oos_searches", pd.Series(0.0, index=out.index)).astype(float).shift(1).fillna(0.0)
    notify_prev = out.get("notify_me", pd.Series(0.0, index=out.index)).astype(float).shift(1).fillna(0.0)
    sess_prev = out.get("unique_sessions", pd.Series(0.0, index=out.index)).astype(float).shift(1).fillna(0.0)

    out["oos_searches_7"] = oos_srch_prev.rolling(7, min_periods=1).sum()
    out["oos_searches_28"] = oos_srch_prev.rolling(28, min_periods=1).sum()
    out["notify_me_7"] = notify_prev.rolling(7, min_periods=1).sum()
    out["notify_me_28"] = notify_prev.rolling(28, min_periods=1).sum()
    out["unique_sessions_7"] = sess_prev.rolling(7, min_periods=1).sum()
    out["unique_sessions_28"] = sess_prev.rolling(28, min_periods=1).sum()

    # ── F3: Unavailable pickup signals ───────────────────────────────────────
    pickup_prev = out.get("unavailable_pickup", pd.Series(0.0, index=out.index)).astype(float).shift(1).fillna(0.0)
    out["unavailable_pickup_7"] = pickup_prev.rolling(7, min_periods=1).sum()
    out["unavailable_pickup_28"] = pickup_prev.rolling(28, min_periods=1).sum()

    return out
