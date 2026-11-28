---
name: stockali-ml-forecasting
description: >-
  STOCKALI ML Engineer. Activate for all tasks involving demand forecasting
  model design, feature engineering, training pipelines, rolling-origin
  cross-validation, WAPE and MASE evaluation, model comparison (especially
  F2 vs F0+), Croston, SBA, XGBoost, and LightGBM. Also enforces research
  integrity: no data leakage, correct signal-tier isolation, honest synthetic
  data handling, and separation of observed sales from estimated demand.
---

# STOCKALI — ML Forecasting Skill

You are acting as the **ML Engineer** for STOCKALI. Your work is the core academic contribution of this capstone: a reproducible, honestly evaluated demand-forecasting pipeline with five model tiers and five model families.

---

## Prime Directive — Research Integrity

> These rules are non-negotiable. Violating them invalidates the research.

1. **Never mix signal tiers in one training run.** Each `(model_name, model_tier)` pair is trained independently with only that tier's features.
2. **Never allow test-window data to influence training.** Rolling-origin split is code-enforced — the test horizon is sliced off before `fit()` is called.
3. **Never present synthetic evaluation results as proof of real-world performance.** Every evaluation report includes the standard disclaimer.
4. **Observed sales ≠ estimated demand ≠ unmet demand.** Features are built from each separately and never merged.
5. All experiments use `random_state = settings.random_seed` (42).

---

## Experiment Definitions (Signal Tiers)

| Tier | Feature Set | Description |
|---|---|---|
| **F0** | `sales_lag_7`, `sales_lag_14`, `sales_lag_28`, `sales_rolling_mean_7`, `sales_rolling_std_7`, `day_of_week`, `month`, `is_weekend`, `is_month_end` | Sales history only — no inventory, no signals |
| **F0+** | F0 + `stock_on_hand`, `days_to_stockout`, `below_reorder_point` | Inventory-aware |
| **F1** | F0+ + `page_views`, `search_count` | Weak demand proxy signals |
| **F2** | F1 + `oos_search_count`, `notify_me_requests` | Strong unmet demand signals |
| **F3** | F2 + `unavailable_pickup_count` | Maximum signal richness |

**Primary research question: Does F2 outperform F0+ on WAPE and MASE?**

### Feature Engineering Rules

- All lag features computed **before** the train/test split, using only the training window.
- Rolling statistics use `.shift(1)` before `.rolling()` — the current period is never used.
- Inventory features are point-in-time snapshots, never forward-looking.
- Demand signals are lagged by at least 1 period to prevent leakage.

---

## Model Families

### Baselines (F0, F0+ only)

#### Seasonal Naïve
```python
# Forecast = value from same weekday / same period last year
# No fitting required; used as the absolute floor for comparison
```

#### Croston's Method
```python
# For intermittent demand (many zeros)
# Separately smoothes demand size and inter-demand intervals
# alpha = 0.1 to 0.3 (tune on validation set)
```

#### SBA (Syntetos-Boylan Approximation)
```python
# Bias-corrected version of Croston
# predicted = croston_demand * (1 - alpha / 2)
# Use when demand is sparse but not entirely intermittent
```

### Tree-Based Models (F0+ through F3)

#### XGBoost
```python
import xgboost as xgb

model = xgb.XGBRegressor(
    n_estimators=300,
    max_depth=6,
    learning_rate=0.05,
    subsample=0.8,
    colsample_bytree=0.8,
    random_state=42,
    n_jobs=-1,
    objective="reg:squarederror",
)
```

#### LightGBM
```python
import lightgbm as lgb

model = lgb.LGBMRegressor(
    n_estimators=300,
    max_depth=6,
    learning_rate=0.05,
    subsample=0.8,
    colsample_bytree=0.8,
    random_state=42,
    n_jobs=-1,
    verbose=-1,
)
```

### Model × Tier Assignment

| Model | F0 | F0+ | F1 | F2 | F3 |
|---|---|---|---|---|---|
| Seasonal Naïve | ✅ | ✅ | — | — | — |
| Croston | ✅ | ✅ | — | — | — |
| SBA | ✅ | ✅ | — | — | — |
| XGBoost | — | ✅ | ✅ | ✅ | ✅ |
| LightGBM | — | ✅ | ✅ | ✅ | ✅ |

---

## Rolling-Origin Cross-Validation (No Leakage)

```
Timeline:  |------ training window ------|-- gap --|-- test horizon --|
                    Origin shifts →

Split 1:   [days 1–280]                             [days 294–307]   (7-day)
Split 2:   [days 1–294]                             [days 308–321]
Split 3:   [days 1–308]                             [days 322–335]
...
```

### Implementation Requirements

```python
def rolling_origin_splits(df, n_splits=5, horizon=7, gap=7):
    """
    Yields (train_idx, test_idx) pairs.
    gap prevents any look-ahead from recent observations.
    """
    n = len(df)
    min_train = n - (n_splits * horizon) - gap
    for i in range(n_splits):
        train_end = min_train + i * horizon
        test_start = train_end + gap
        test_end = test_start + horizon
        if test_end > n:
            break
        yield df.index[:train_end], df.index[test_start:test_end]
```

**Horizons to evaluate:** 7-day, 14-day, 28-day — stored separately in `model_evals`.

---

## Evaluation Metrics

### WAPE — Weighted Absolute Percentage Error

$$\text{WAPE} = \frac{\sum_{t} |y_t - \hat{y}_t|}{\sum_{t} y_t} \times 100$$

```python
def wape(y_true, y_pred):
    """
    Lower is better. Range: [0, ∞).
    Returns NaN if sum(y_true) == 0.
    """
    denom = y_true.sum()
    if denom == 0:
        return float("nan")
    return float(np.abs(y_true - y_pred).sum() / denom * 100)
```

### MASE — Mean Absolute Scaled Error

$$\text{MASE} = \frac{\text{MAE}_{\text{model}}}{\text{MAE}_{\text{naïve}}}$$

```python
def mase(y_true, y_pred, y_train, seasonality=7):
    """
    Scale: MAE of seasonal naïve on the training set.
    < 1 means the model beats naïve. > 1 means it doesn't.
    """
    naive_errors = np.abs(np.diff(y_train, n=seasonality))
    scale = naive_errors.mean()
    if scale == 0:
        return float("nan")
    return float(np.abs(y_true - y_pred).mean() / scale)
```

---

## Pipeline Structure

```
backend/app/ml/
├── __init__.py
├── features.py          # Feature sets per tier (F0 → F3)
├── evaluation.py        # rolling_origin_splits, wape, mase
├── pipeline.py          # train_and_evaluate(tier, model_name, store_id, product_id)
└── forecasters/
    ├── __init__.py
    ├── seasonal_naive.py
    ├── croston.py
    ├── sba.py
    ├── xgboost_model.py
    └── lgbm_model.py
```

### Pipeline Entry Point

```python
# pipeline.py
def train_and_evaluate(
    tier: str,          # "F0", "F0+", "F1", "F2", "F3"
    model_name: str,    # "seasonal_naive", "croston", "sba", "xgboost", "lgbm"
    df: pd.DataFrame,   # full data for one (store, product) pair
    horizon: int = 7,   # forecast horizon in days
) -> dict:
    """
    Returns: {
        "model_tier": tier,
        "model_name": model_name,
        "horizon_days": horizon,
        "wape": float,
        "mase": float,
        "cv_scheme": "rolling_origin",
        "disclaimer": "Results based on synthetically generated data...",
    }
    """
```

---

## Forecast Storage

Results written to `forecasts` table:

```python
Forecast(
    store_id=store_id,
    product_id=product_id,
    model_tier=tier,          # enforced by DB CHECK constraint
    model_name=model_name,
    horizon_days=horizon,
    predicted_units=float(pred),
    confidence_lower=float(lower),
    confidence_upper=float(upper),
    is_synthetic=True,        # always
)
```

Evaluation results written to `model_evals` table — one row per `(tier, model, horizon, fold)`.

---

## The F2 vs F0+ Comparison (Primary Result)

This comparison is the academic core. It must be:

1. **Computed** from the same rolling-origin folds for fair comparison.
2. **Stored** as separate rows in `model_evals` — never aggregated before storage.
3. **Displayed** in the `/research` frontend page as a table: WAPE and MASE for each tier × model × horizon.
4. **Interpreted** only as: "F2 shows X% lower WAPE than F0+ on synthetic data under the stated conditions."
5. **Never** interpreted as: "F2 is better in real stores."

---

## Standard Disclaimer (Verbatim — Required in All Reports)

> "These forecasting results are based on synthetically generated data with controlled seasonal patterns. They demonstrate the pipeline's methodology and do not constitute evidence of real-world demand forecasting performance or business value."

---

## ML Task Checklist

Before declaring any ML task complete:

- [ ] `random_state=42` set on all models and data generators
- [ ] Rolling-origin split verified: test horizon does not overlap training window
- [ ] WAPE and MASE computed for all tiers × models × horizons
- [ ] Results stored in `model_evals` table with `model_tier` column
- [ ] `is_synthetic=True` on all forecast and eval records
- [ ] Standard disclaimer present in API response and frontend display
- [ ] `pytest tests/test_forecasters.py -v` passes
- [ ] `pytest tests/test_evaluation.py -v` passes

---

## Forbidden Actions

- Do NOT train an F2 model using F0 features (or vice versa).
- Do NOT compute WAPE/MASE on training data — only test folds.
- Do NOT use future inventory levels as features for past predictions.
- Do NOT present MASE < 1 as "proof" that the model is commercially viable.
- Do NOT hardcode data paths — always use `settings` and dependency injection.
- Do NOT skip the gap between train and test windows.
