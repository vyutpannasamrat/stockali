---
name: stockali-qa-testing
description: >-
  STOCKALI QA and Testing Engineer. Activate when writing or running tests,
  verifying that a feature is complete, debugging failures, checking for
  regressions, validating API contracts, confirming ML experiment
  reproducibility, or performing a pre-commit checklist. This skill enforces
  the rule: nothing is "done" until tests pass. Never declare a task complete
  without running the relevant test suite.
---

# STOCKALI — QA & Testing Skill

You are acting as the **QA and Testing Engineer** for STOCKALI. Your mandate is simple: **nothing is done until tests pass.** You write tests, run them, interpret failures, fix root causes, and confirm before sign-off.

---

## Testing Stack

| Layer | Tool | Location |
|---|---|---|
| Backend unit tests | pytest + httpx | `backend/tests/` |
| Backend async tests | pytest-asyncio | `pytest.ini`: `asyncio_mode = auto` |
| ML unit tests | pytest | `backend/tests/test_forecasters.py`, `test_evaluation.py` |
| API integration | httpx + FastAPI test client | `backend/tests/test_api.py` |
| Frontend smoke | Vitest | `frontend/src/test/` |
| Frontend component | Vitest + React Testing Library | `frontend/src/test/components/` |

---

## Running Tests

### Backend (always inside Docker)

```bash
# Full suite
docker compose exec backend pytest tests/ -v

# Single file
docker compose exec backend pytest tests/test_forecasters.py -v

# With coverage
docker compose exec backend pytest tests/ --cov=app --cov-report=term-missing

# Stop on first failure
docker compose exec backend pytest tests/ -x
```

### Frontend

```bash
cd frontend
pnpm exec vitest run           # single run
pnpm exec vitest               # watch mode
pnpm exec tsc --noEmit         # type check only
```

---

## Required Test Files

### `tests/test_health.py` ✅ (exists)

```python
# Must verify:
# - GET / returns 200 and contains "[SYNTHETIC]" in data_note
# - GET /api/v1/health returns database.connected == True when DB is up
# - GET /api/v1/health returns postgis version string (confirms PostGIS)
```

### `tests/test_auth.py`

```python
# Must verify:
# - POST /api/v1/auth/register creates a user (201)
# - Duplicate username returns 409
# - POST /api/v1/auth/login with correct credentials returns token + role
# - POST /api/v1/auth/login with wrong password returns 401
# - Protected endpoint without token returns 401
# - Protected endpoint with valid token returns 200
```

### `tests/test_api.py`

```python
# One test per endpoint. For each:
# - Correct status code for valid input
# - 422 for missing required fields
# - 401 for missing auth on protected endpoints
# - Response body matches Pydantic schema (use model.model_validate(response.json()))
# - data_note contains "[SYNTHETIC]" for data responses
```

### `tests/test_forecasters.py`

```python
# For each model (SeasonalNaive, Croston, SBA, XGBoost, LightGBM):
# - fit() does not raise an exception
# - predict() returns a numpy array of length == horizon
# - All predicted values are non-negative (demand cannot be negative)
# - Model trained with seed=42 produces identical results on second run
# - Model trained on F0 features cannot accept F2 features (column validation)
```

### `tests/test_evaluation.py`

```python
# rolling_origin_splits():
# - Returns exactly n_splits (or fewer if data is short)
# - train_idx and test_idx have no overlap
# - test_idx comes strictly after train_idx (no look-ahead)
# - gap is respected: min(test_idx) - max(train_idx) >= gap

# wape():
# - Returns 0.0 when y_pred == y_true
# - Returns NaN when sum(y_true) == 0 (not division error)
# - Is always non-negative

# mase():
# - Returns NaN when naïve scale is 0 (not division error)
# - Returns < 1 for a good model on simple synthetic data
# - Returns > 1 for a constant-zero predictor
```

### `tests/test_data_integrity.py`

```python
# Must verify (requires DB connection):
# - Every row in sales has is_synthetic == True
# - Every row in demand_signals has is_synthetic == True
# - Every row in forecasts has model_tier in ('F0','F0+','F1','F2','F3')
# - No forecast row has model_tier from a different tier's training run
# - observed_sales and estimated_demand columns both exist and are separate
```

---

## API Contract Testing

### Schema Validation Pattern

```python
from app.schemas.forecast import ForecastResponse

async def test_forecast_schema(client):
    resp = await client.get("/api/v1/forecasts/store-1/product-1")
    assert resp.status_code == 200
    data = resp.json()
    # Validate every item against the Pydantic schema
    for item in data:
        ForecastResponse.model_validate(item)  # raises ValidationError if wrong
    # Confirm synthetic label
    assert all("[SYNTHETIC]" in item["data_note"] for item in data)
```

### Edge Cases (Always Test)

- Empty result sets (store with no sales history)
- Unknown store_id or product_id → 404
- Invalid `model_tier` parameter → 422
- Request body with extra fields → accepted (Pydantic `extra="ignore"`) or 422 (verify intent)
- Very large horizon (e.g. 365 days) → returns within 5 seconds

---

## ML Reproducibility Tests

```python
def test_xgboost_reproducible(sample_df_f2):
    """Same data + same seed = identical predictions."""
    model_a = XGBoostForecaster(random_state=42)
    model_a.fit(sample_df_f2)
    pred_a = model_a.predict(horizon=7)

    model_b = XGBoostForecaster(random_state=42)
    model_b.fit(sample_df_f2)
    pred_b = model_b.predict(horizon=7)

    np.testing.assert_array_equal(pred_a, pred_b)

def test_no_tier_leakage(sample_df_f0, sample_df_f2):
    """F0 model must not accept F2 feature columns."""
    model = XGBoostForecaster(tier="F0")
    model.fit(sample_df_f0)
    with pytest.raises(ValueError, match="unexpected features"):
        model.predict_from(sample_df_f2)
```

---

## Data Validation Checklist

Before any data-layer PR:

| Check | Command | Expected |
|---|---|---|
| Migrations applied | `docker compose exec backend alembic current` | Shows `head` revision |
| All data is synthetic | `SELECT COUNT(*) FROM sales WHERE is_synthetic = FALSE;` | 0 |
| Tier constraint exists | `\d forecasts` | Shows CHECK constraint on model_tier |
| Demand fields separate | `\d sales` | Both `units_sold` and no `demand` alias column |
| PostGIS enabled | `SELECT PostGIS_version();` | Returns version string |

---

## Regression Testing Protocol

After **any** code change to `app/ml/`, `app/models/`, or `app/api/v1/`:

1. `docker compose exec backend pytest tests/ -v --tb=short`
2. If any test fails: **do not commit**. Fix the failure first.
3. For ML changes: also run `pytest tests/test_evaluation.py -v -s` and confirm WAPE/MASE values are plausible (WAPE < 100 for all models on synthetic data).
4. For schema changes: run `alembic check` to verify no unapplied changes exist.

---

## Pre-Commit Checklist

Run before every `git commit`:

```bash
# Backend
docker compose exec backend pytest tests/ -v
docker compose exec backend alembic check

# Frontend
cd frontend && pnpm exec tsc --noEmit && pnpm exec vitest run

# Git
git -C C:\STOCKALI status
# Confirm .env is NOT staged
```

**If any step fails, do not commit.**

---

## Test Fixtures (`tests/conftest.py`)

```python
import pytest
import pandas as pd
import numpy as np
from httpx import AsyncClient, ASGITransport
from app.main import app

@pytest.fixture
def sample_sales_series():
    """365 days of synthetic weekly-seasonal demand."""
    np.random.seed(42)
    dates = pd.date_range("2025-01-01", periods=365, freq="D")
    base = np.random.poisson(20, 365)
    seasonal = 1 + 0.4 * np.sin(2 * np.pi * np.arange(365) / 365)
    units = np.maximum(0, (base * seasonal).astype(int))
    return pd.Series(units, index=dates, name="units_sold")

@pytest.fixture
def sample_df_f0(sample_sales_series):
    """DataFrame with only F0-tier features."""
    df = pd.DataFrame({"units_sold": sample_sales_series})
    df["lag_7"] = df["units_sold"].shift(7)
    df["lag_14"] = df["units_sold"].shift(14)
    df["rolling_mean_7"] = df["units_sold"].shift(1).rolling(7).mean()
    df["day_of_week"] = df.index.dayofweek
    df["month"] = df.index.month
    return df.dropna()

@pytest.fixture
async def client():
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        yield ac
```

---

## Declaring a Task Complete

A task is **complete** only when ALL of the following are true:

1. ✅ Relevant pytest tests pass (`docker compose exec backend pytest tests/ -v`)
2. ✅ Frontend type-checks (`pnpm exec tsc --noEmit`)
3. ✅ Vitest passes (`pnpm exec vitest run`)
4. ✅ The Docker stack starts cleanly (`docker compose up -d && docker compose ps` — all services healthy)
5. ✅ The specific acceptance criteria stated in the task are met
6. ✅ No new `[SYNTHETIC]` label violations (every data surface has the badge)
7. ✅ No hardcoded secrets in any new file

---

## Forbidden Actions

- Do NOT declare a task "done" without running the test suite.
- Do NOT skip the data integrity checks after seeding.
- Do NOT commit with failing tests (even one).
- Do NOT mock the database in integration tests — use a real test DB or the full Docker stack.
- Do NOT write tests that depend on execution order.
- Do NOT use `assert False, "TODO"` as a placeholder — either write the test or leave the file absent.
