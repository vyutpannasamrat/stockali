"""Pydantic schemas for Forecasts, Replenishment, and Model Experiments."""
import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


SignalTier = Literal["F0", "F0+", "F1", "F2", "F3"]

RESEARCH_DISCLAIMER = (
    "These forecasting results are based on synthetically generated data with controlled "
    "seasonal patterns. They demonstrate the pipeline's methodology and do not constitute "
    "evidence of real-world demand forecasting performance or business value."
)


class ForecastGenerateRequest(BaseModel):
    tiers: list[SignalTier] = Field(default=["F0", "F0+", "F1", "F2", "F3"])
    horizon_days: int = Field(default=7, ge=1, le=28)
    run_evaluation: bool = True


class ForecastResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    store_id: uuid.UUID
    product_id: uuid.UUID
    model_tier: str
    model_name: str
    forecast_date: date
    forecast_origin: date | None = None
    horizon_days: int
    predicted_units: float  # Estimated demand, separate from observed sales
    confidence_lower: float | None = None
    confidence_upper: float | None = None
    run_id: uuid.UUID | None = None
    model_version: str | None = None
    is_synthetic: bool = True
    created_at: datetime
    data_note: str = "[SYNTHETIC] Estimated demand forecast."


class ReplenishmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    store_id: uuid.UUID
    product_id: uuid.UUID
    store_name: str | None = None
    product_name: str | None = None
    model_tier: str
    current_stock: int
    pending_orders: int
    lead_time_days: int
    forecast_demand_lead_time: float | None = None
    safety_stock: float
    suggested_reorder_qty: int
    days_of_stock_remaining: float | None = None
    risk_level: str
    explanation: str
    run_id: uuid.UUID | None = None
    forecast_status: str = "available"
    unavailable_reason: str | None = None
    is_synthetic: bool = True
    created_at: datetime
    data_note: str = "[SYNTHETIC]"


class ModelExperimentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    run_id: uuid.UUID | None = None
    store_id: uuid.UUID | None = None
    experiment_name: str
    model_tier: str
    model_name: str
    horizon_days: int
    wape: float | None = None
    mase: float | None = None
    relative_wape_improvement: float | None = None
    ci_lower: float | None = None
    ci_upper: float | None = None
    cv_scheme: str
    random_seed: int
    n_series: int
    n_folds: int
    feature_importance_json: str | None = None
    error_distribution_json: str | None = None
    dataset_version: str | None = None
    feature_version: str | None = None
    evaluation_status: str = "valid"
    is_synthetic: bool = True
    evaluated_at: datetime
    disclaimer: str = RESEARCH_DISCLAIMER
