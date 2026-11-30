"""ML Forecasting, Evaluation, and Model Comparison endpoints."""
import json
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_accessible_store_ids, require_roles, require_store_access
from app.ml.pipeline import run_ml_pipeline
from app.models import Forecast, ModelExperiment, User
from app.schemas.forecast import (
    RESEARCH_DISCLAIMER,
    ForecastGenerateRequest,
    ForecastResponse,
    ModelExperimentResponse,
)

router = APIRouter()


@router.post("/generate")
async def generate_forecasts(
    payload: ForecastGenerateRequest | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("retailer", "admin")),
):
    """
    Trigger the ML pipeline (rolling-origin CV across F0–F3, 7-day forecast generation,
    and replenishment recommendations), scoped to the caller's accessible stores.
    """
    req = payload or ForecastGenerateRequest()
    accessible = await get_accessible_store_ids(db, current_user)
    result = await run_ml_pipeline(
        db,
        tiers=list(req.tiers),
        horizon_days=req.horizon_days,
        run_evaluation=req.run_evaluation,
        store_ids=accessible,
    )
    return {
        **result,
        "disclaimer": RESEARCH_DISCLAIMER,
        "data_note": "[SYNTHETIC] Forecasts are estimated demand on synthetic data.",
    }


@router.get("/store/{store_id}", response_model=list[ForecastResponse])
async def get_store_forecasts(
    store_id: uuid.UUID,
    product_id: uuid.UUID | None = None,
    model_tier: str | None = Query(default=None, pattern="^(F0|F0\\+|F1|F2|F3)$"),
    model_name: str | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("retailer", "staff", "admin")),
):
    await require_store_access(db, current_user, store_id)
    stmt = select(Forecast).where(Forecast.store_id == store_id)
    if product_id:
        stmt = stmt.where(Forecast.product_id == product_id)
    if model_tier:
        stmt = stmt.where(Forecast.model_tier == model_tier)
    if model_name:
        stmt = stmt.where(Forecast.model_name == model_name)
    stmt = stmt.order_by(Forecast.forecast_date.asc(), Forecast.model_tier).limit(500)
    rows = (await db.execute(stmt)).scalars().all()
    return [ForecastResponse.model_validate(r) for r in rows]


@router.get("/product/{product_id}", response_model=list[ForecastResponse])
async def get_product_forecasts(
    product_id: uuid.UUID,
    model_tier: str | None = Query(default=None, pattern="^(F0|F0\\+|F1|F2|F3)$"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("retailer", "staff", "admin")),
):
    accessible = await get_accessible_store_ids(db, current_user)
    stmt = select(Forecast).where(Forecast.product_id == product_id)
    if accessible is not None:
        stmt = stmt.where(Forecast.store_id.in_(accessible))
    if model_tier:
        stmt = stmt.where(Forecast.model_tier == model_tier)
    stmt = stmt.order_by(Forecast.forecast_date.asc()).limit(500)
    rows = (await db.execute(stmt)).scalars().all()
    return [ForecastResponse.model_validate(r) for r in rows]


@router.get("/models/performance", response_model=list[ModelExperimentResponse])
async def get_model_performance(db: AsyncSession = Depends(get_db)):
    rows = (
        await db.execute(
            select(ModelExperiment).order_by(
                ModelExperiment.n_series.desc(),
                ModelExperiment.evaluated_at.desc(),
                ModelExperiment.model_name,
                ModelExperiment.model_tier,
            )
        )
    ).scalars().all()
    return [ModelExperimentResponse.model_validate(r) for r in rows]


@router.get("/models/feature-importance")
async def get_feature_importance(
    model_tier: str = Query(default="F2", pattern="^(F0|F0\\+|F1|F2|F3)$"),
    model_name: str = Query(default="lgbm"),
    db: AsyncSession = Depends(get_db),
):
    exp = (
        await db.execute(
            select(ModelExperiment)
            .where(
                ModelExperiment.model_tier == model_tier,
                ModelExperiment.model_name == model_name,
            )
            .order_by(ModelExperiment.n_series.desc(), ModelExperiment.evaluated_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()

    if not exp or not exp.feature_importance_json:
        return {
            "model_tier": model_tier,
            "model_name": model_name,
            "features": [],
            "disclaimer": RESEARCH_DISCLAIMER,
        }

    imp_dict = json.loads(exp.feature_importance_json)
    return {
        "model_tier": model_tier,
        "model_name": model_name,
        "features": [{"feature": k, "importance": v} for k, v in imp_dict.items()],
        "disclaimer": RESEARCH_DISCLAIMER,
    }


@router.get("/compare")
async def compare_tiers(db: AsyncSession = Depends(get_db)):
    """
    Primary Research Comparison: F2 vs F0+ (plus F0, F1, F3) across models.
    Honest reporting: reports exact measured WAPE/MASE deltas without overclaiming.
    """
    rows = (
        await db.execute(
            select(ModelExperiment).order_by(
                ModelExperiment.n_series.desc(),
                ModelExperiment.evaluated_at.desc(),
                ModelExperiment.model_name,
                ModelExperiment.model_tier,
            )
        )
    ).scalars().all()

    experiments = [ModelExperimentResponse.model_validate(r) for r in rows]
    synthetic_experiments = [e for e in experiments if e.is_synthetic]
    m5_experiments = [e for e in experiments if not e.is_synthetic]

    f2_vs_f0_plus = []
    for mname in ("xgboost", "lgbm"):
        f0p = next(
            (
                e for e in synthetic_experiments
                if e.model_name == mname and e.model_tier == "F0+" and e.wape is not None and e.evaluation_status == "valid"
            ),
            None,
        )
        f2 = next(
            (
                e for e in synthetic_experiments
                if e.model_name == mname and e.model_tier == "F2" and e.wape is not None and e.evaluation_status == "valid"
            ),
            None,
        )
        f3 = next(
            (
                e for e in synthetic_experiments
                if e.model_name == mname and e.model_tier == "F3" and e.wape is not None and e.evaluation_status == "valid"
            ),
            None,
        )
        if f0p and f2:
            f2_vs_f0_plus.append(
                {
                    "model_name": mname,
                    "f0_plus_wape": f0p.wape,
                    "f2_wape": f2.wape,
                    "f3_wape": f3.wape if f3 else None,
                    "f0_plus_mase": f0p.mase,
                    "f2_mase": f2.mase,
                    "wape_delta_pct": f2.relative_wape_improvement,
                }
            )

    return {
        "experiments": synthetic_experiments,
        "m5_experiments": m5_experiments,
        "f2_vs_f0_plus_summary": f2_vs_f0_plus,
        "disclaimer": RESEARCH_DISCLAIMER,
        "m5_note": (
            "[REAL M5 DATA] Kaggle M5 Forecasting Accuracy (historical sales, prices, calendar only). "
            "M5 does not contain stockout logs or customer search/notify-me signals."
        ),
        "data_note": "[SYNTHETIC]",
    }
