"""Forecast, ReplenishmentRecommendation, and ModelExperiment ORM models."""
import uuid
from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base

TIER_CHECK = "model_tier IN ('F0', 'F0+', 'F1', 'F2', 'F3')"


class Forecast(Base):
    __tablename__ = "forecasts"
    __table_args__ = (
        CheckConstraint(TIER_CHECK, name="chk_forecast_model_tier"),
        CheckConstraint("predicted_units >= 0", name="chk_predicted_units_nonneg"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    store_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("stores.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    model_tier: Mapped[str] = mapped_column(String(8), nullable=False, index=True)
    model_name: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    forecast_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    forecast_origin: Mapped[date | None] = mapped_column(Date, nullable=True)
    horizon_days: Mapped[int] = mapped_column(Integer, nullable=False, default=7)
    predicted_units: Mapped[float] = mapped_column(Float, nullable=False)
    confidence_lower: Mapped[float | None] = mapped_column(Float, nullable=True)
    confidence_upper: Mapped[float | None] = mapped_column(Float, nullable=True)
    run_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    model_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class ReplenishmentRecommendation(Base):
    __tablename__ = "replenishment_recommendations"
    __table_args__ = (
        CheckConstraint(TIER_CHECK, name="chk_replenishment_model_tier"),
        CheckConstraint("suggested_reorder_qty >= 0", name="chk_reorder_qty_nonneg"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    store_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("stores.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    model_tier: Mapped[str] = mapped_column(String(8), nullable=False)
    current_stock: Mapped[int] = mapped_column(Integer, nullable=False)
    pending_orders: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    lead_time_days: Mapped[int] = mapped_column(Integer, nullable=False)
    forecast_demand_lead_time: Mapped[float | None] = mapped_column(Float, nullable=True)
    safety_stock: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    suggested_reorder_qty: Mapped[int] = mapped_column(Integer, nullable=False)
    days_of_stock_remaining: Mapped[float | None] = mapped_column(Float, nullable=True)
    risk_level: Mapped[str] = mapped_column(String(16), nullable=False, default="ok")
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    run_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    forecast_status: Mapped[str] = mapped_column(String(32), nullable=False, default="available")
    unavailable_reason: Mapped[str | None] = mapped_column(String(256), nullable=True)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class ModelExperiment(Base):
    __tablename__ = "model_experiments"
    __table_args__ = (
        CheckConstraint(TIER_CHECK, name="chk_experiment_model_tier"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    run_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    store_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("stores.id", ondelete="CASCADE"), nullable=True
    )
    experiment_name: Mapped[str] = mapped_column(String(128), nullable=False)
    model_tier: Mapped[str] = mapped_column(String(8), nullable=False, index=True)
    model_name: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    horizon_days: Mapped[int] = mapped_column(Integer, nullable=False, default=7)
    wape: Mapped[float | None] = mapped_column(Float, nullable=True)
    mase: Mapped[float | None] = mapped_column(Float, nullable=True)
    relative_wape_improvement: Mapped[float | None] = mapped_column(Float, nullable=True)
    ci_lower: Mapped[float | None] = mapped_column(Float, nullable=True)
    ci_upper: Mapped[float | None] = mapped_column(Float, nullable=True)
    cv_scheme: Mapped[str] = mapped_column(String(64), nullable=False, default="rolling_origin")
    random_seed: Mapped[int] = mapped_column(Integer, nullable=False, default=42)
    n_series: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    n_folds: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    feature_importance_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_distribution_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    dataset_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    feature_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    evaluation_status: Mapped[str] = mapped_column(String(32), nullable=False, default="valid")
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    evaluated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
