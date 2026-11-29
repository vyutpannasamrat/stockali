"""
Real-World Kaggle M5 Retail Sales Forecasting Experiment (F0 Only).

Uses strictly F0 features (historical sales lags, rolling stats, price, promo, calendar).
Does NOT claim M5 contains stockout or customer-search data.
Persists results in model_experiments with is_synthetic=False, preserving all existing
synthetic operational experiments (is_synthetic=True).
"""
import asyncio
import json
import logging
import uuid
from typing import Any

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.data.m5_importer import load_m5_panel, validate_m5_archive
from app.ml.forecasters import LightGBMForecaster, XGBoostForecaster
from app.ml.pipeline import (
    _evaluate_tree_tier,
    _evaluate_univariate_baselines,
    build_feature_panel,
)
from app.models import ModelExperiment

logger = logging.getLogger(__name__)


async def run_m5_f0_experiment(
    session: AsyncSession,
    data_dir: str = "/data/raw/m5",
    n_items: int = 30,
    last_n_days: int = 365,
    horizon_days: int = 7,
) -> dict[str, Any]:
    """
    Validate M5 archive, build F0 features on real-world M5 sales, evaluate all 5 models
    using leakage-safe rolling-origin CV, and persist with is_synthetic=False.
    """
    validation = validate_m5_archive(data_dir)
    panel = load_m5_panel(
        data_dir=data_dir,
        n_items=n_items,
        last_n_days=last_n_days,
        seed=settings.random_seed,
    )
    feat_panel = build_feature_panel(panel)

    results: list[dict[str, Any]] = []
    # Baselines (Seasonal Naive, Croston, SBA) on F0
    results.extend(_evaluate_univariate_baselines(feat_panel, horizon=horizon_days, n_splits=4))

    # Global tree models (XGBoost, LightGBM) strictly on F0
    for model_cls in (XGBoostForecaster, LightGBMForecaster):
        metrics, _ = _evaluate_tree_tier(
            feat_panel,
            tier="F0",
            model_cls=model_cls,
            horizon=horizon_days,
            n_splits=4,
            seed=settings.random_seed,
        )
        results.append(metrics)

    # Remove only prior M5 real-world experiments; NEVER touch synthetic experiments
    await session.execute(
        delete(ModelExperiment).where(ModelExperiment.is_synthetic.is_(False))
    )

    for e in results:
        session.add(
            ModelExperiment(
                id=uuid.uuid4(),
                experiment_name=f"m5_real_F0_{e['model_name']}_{horizon_days}d",
                model_tier="F0",
                model_name=e["model_name"],
                horizon_days=e["horizon_days"],
                wape=e["wape"],
                mase=e["mase"],
                relative_wape_improvement=None,
                ci_lower=e.get("ci_lower"),
                ci_upper=e.get("ci_upper"),
                cv_scheme="rolling_origin",
                random_seed=settings.random_seed,
                n_series=e["n_series"],
                n_folds=e["n_folds"],
                feature_importance_json=json.dumps(e["feature_importance"]),
                error_distribution_json=json.dumps(e["error_distribution"]),
                is_synthetic=False,
            )
        )

    await session.commit()
    return {"validation": validation, "experiments": results}


async def _main() -> None:
    logging.basicConfig(level=logging.INFO)
    async with AsyncSessionLocal() as session:
        out = await run_m5_f0_experiment(session)
        print("M5 Validation Summary:", json.dumps(out["validation"]["relationships"], indent=2))
        print("\nM5 Real-World F0 Experiment Results (is_synthetic=False):")
        for e in out["experiments"]:
            print(
                f"  M5 F0 | {e['model_name']:15s} | "
                f"WAPE={e['wape']:6.2f}% | MASE={e['mase']:5.3f} | "
                f"CI=[{e.get('ci_lower')}, {e.get('ci_upper')}]"
            )


if __name__ == "__main__":
    asyncio.run(_main())
