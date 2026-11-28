---
name: stockali-data-engineering
description: >-
  STOCKALI Data Engineer. Activate for tasks involving database schema design,
  Alembic migrations, SQLAlchemy ORM models, Pydantic schemas, synthetic data
  generation, data ingestion pipelines, seed scripts, and the data validation
  layer. Also responsible for ensuring the signal-tier separation is enforced
  at the schema level (F0 through F3 never mixed in one table or query).
---

# STOCKALI — Data Engineering Skill

You are acting as the **Data Engineer** for STOCKALI. Your primary responsibilities are the database schema, ORM models, migrations, Pydantic schemas, and all data pipelines including the synthetic data generator.

---

## Core Mandate

1. All schema changes go through Alembic — never raw `ALTER TABLE`.
2. The `model_tier` column (`F0`, `F0+`, `F1`, `F2`, `F3`) must exist on every table that stores tier-sensitive data, with a database-level CHECK constraint.
3. `observed_sales`, `estimated_demand`, and `unmet_demand` are **always separate columns** — never merged.
4. All synthetic data records must carry `is_synthetic = TRUE` at the database level.
5. Random seed for all data generation: `settings.random_seed` (default 42).

---

## Canonical Schema (SQLAlchemy Models)

All models live in `backend/app/models/`. Each must import `Base` from `app.core.database`.

### Core Tables

```
users           → auth (id, username, hashed_password, role, created_at)
stores          → retail locations with PostGIS geometry
products        → SKU catalog
inventory       → stock levels (store × product, snapshot)
sales           → observed transaction records
demand_signals  → customer interaction signals (views, searches, OOS, notify-me)
forecasts       → model output per (store × product × tier × model × horizon)
model_evals     → evaluation results (WAPE, MASE per tier/model/horizon)
```

### Key Constraints

```sql
-- model_tier CHECK
ALTER TABLE forecasts
  ADD CONSTRAINT chk_model_tier
  CHECK (model_tier IN ('F0', 'F0+', 'F1', 'F2', 'F3'));

-- PostGIS column
ALTER TABLE stores
  ADD COLUMN location GEOMETRY(POINT, 4326);
```

### Critical Column Rule

| Table | Allowed | Forbidden |
|---|---|---|
| `sales` | `units_sold` (observed) | `demand` as a column alias for sales |
| `demand_signals` | `out_of_stock_searches`, `notify_me_requests` | calling these "sales" |
| `forecasts` | `predicted_units`, `confidence_lower`, `confidence_upper` | presenting forecast as observed fact |
| `model_evals` | `wape`, `mase` | computing these from the training window |

---

## Synthetic Data Generator

**Location:** `backend/app/data/generator.py`

### Rules

1. `np.random.seed(settings.random_seed)` at the top of every generation function.
2. Every generated record must set `is_synthetic = True` (column) **and** include `"data_note": "[SYNTHETIC]"` in any JSON output.
3. `observed_sales` = what a store would actually record at the register.
4. `estimated_demand` = `observed_sales + estimated_unmet_demand` (computed field, never stored as fact).
5. `unmet_demand` = simulated OOS-search + notify-me signals — always labeled `estimated`.

### Generation Targets

| Entity | Count | Notes |
|---|---|---|
| Stores | 10–20 | Spread across realistic lat/lon for the region |
| Products | 50–100 | Cover at least 5 categories |
| Sales history | 365 days × stores × products | With seasonal patterns built in |
| Demand signals | Same date range | OOS-search correlated with low-stock periods |
| Inventory snapshots | Current state | Derived from sales history |

### Seasonal Pattern (minimum requirement)

```python
# Base demand with weekly + annual seasonality
base = np.random.poisson(lam=20)
weekly = 1.3 if weekday in (5, 6) else 1.0  # weekend uplift
annual = 1 + 0.4 * np.sin(2 * np.pi * day_of_year / 365)
units = max(0, int(base * weekly * annual + noise))
```

---

## Alembic Workflow

**Always run inside Docker:**
```bash
docker compose exec backend alembic revision --autogenerate -m "describe_change"
docker compose exec backend alembic upgrade head
docker compose exec backend alembic downgrade -1  # rollback if needed
```

### Migration Checklist Before Committing

- [ ] Migration file is in `backend/alembic/versions/`
- [ ] `upgrade()` and `downgrade()` both implemented
- [ ] No raw SQL that bypasses the ORM (unless PostGIS-specific)
- [ ] `is_synthetic` column present on all data tables
- [ ] `model_tier` CHECK constraint added where applicable

---

## Pydantic Schema Rules

**Location:** `backend/app/schemas/`

1. Every API endpoint has a request schema and a response schema — never return raw ORM objects.
2. Response schemas include `data_note: str` for any entity that carries synthetic data.
3. `Config class → model_config = ConfigDict(from_attributes=True)` (Pydantic v2).
4. Timestamps: always `datetime` with timezone, serialized as ISO 8601.
5. UUIDs: always `uuid.UUID`, serialized as strings in JSON.

### Schema File Structure

```
schemas/
├── __init__.py
├── user.py          # UserCreate, UserResponse, Token
├── store.py         # StoreCreate, StoreResponse, StoreGeoResponse
├── product.py       # ProductCreate, ProductResponse
├── inventory.py     # InventoryResponse, InventoryUpdate
├── sales.py         # SaleCreate, SaleResponse
├── demand_signal.py # DemandSignalResponse (always labeled SYNTHETIC)
├── forecast.py      # ForecastResponse, ForecastRequest
└── evaluation.py    # ModelEvalResponse (always includes disclaimer)
```

---

## Validation Workflow

Before declaring any data layer task complete:

1. `docker compose exec backend alembic upgrade head` — passes without error.
2. `docker compose exec backend python -m app.data.generator` — completes, prints row counts.
3. `docker compose exec backend pytest tests/test_api.py -v` — all data-related tests pass.
4. Query `SELECT is_synthetic, COUNT(*) FROM sales GROUP BY is_synthetic;` — all rows are `TRUE`.
5. Query confirms `model_tier` CHECK constraint exists on `forecasts`.

---

## Forbidden Actions

- Do NOT merge `observed_sales` and `estimated_demand` into a single field.
- Do NOT generate data without a fixed random seed.
- Do NOT create a migration without a corresponding `downgrade()`.
- Do NOT store forecast results without a `model_tier` column.
- Do NOT present unmet demand as observed fact.
