"""
STOCKALI End-to-End ML Training, Evaluation, Forecasting & Replenishment Pipeline.

Enforces:
- Strict signal-tier isolation (F0, F0+, F1, F2, F3)
- Rolling-origin cross-validation (no temporal leakage)
- WAPE, MASE, 95% bootstrap CI, relative WAPE improvement vs F0+
- Persistence of experiments, 7-day forecasts, and replenishment recommendations
"""
import json
import logging
import math
import uuid
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.ml.evaluation import (
    block_bootstrap_wape_ci,
    bootstrap_wape_ci,
    mase,
    per_series_mase,
    relative_wape_improvement,
    rolling_origin_splits,
    wape,
)
from app.ml.features import (
    SIGNAL_TIERS,
    build_features_for_series,
    get_tier_features,
)
from app.ml.forecasters import (
    CrostonForecaster,
    LightGBMForecaster,
    SBAForecaster,
    SeasonalNaiveForecaster,
    XGBoostForecaster,
)
from app.models import (
    CustomerEvent,
    Forecast,
    InventorySnapshot,
    ModelExperiment,
    Product,
    ReplenishmentRecommendation,
    Sale,
    Store,
    StoreProduct,
)

logger = logging.getLogger(__name__)
ARTIFACT_DIR = Path("/app/ml_artifacts")


async def load_panel_dataframe(session: AsyncSession) -> pd.DataFrame:
    """
    Load daily sales, inventory snapshots, and deduplicated non-bot customer events
    into a unified panel DataFrame indexed by (store_id, product_id, date).
    """
    sales_q = await session.execute(
        select(
            Sale.store_id,
            Sale.product_id,
            Sale.sale_date,
            Sale.units_sold,
            Sale.price,
            Sale.is_promo,
        )
    )
    sales_df = pd.DataFrame(
        sales_q.all(),
        columns=["store_id", "product_id", "date", "units_sold", "price", "is_promo"],
    )
    if sales_df.empty:
        return pd.DataFrame()

    # Aggregate multiple intra-day sales transactions into daily store-product observations
    sales_df = (
        sales_df.groupby(["store_id", "product_id", "date"], as_index=False)
        .agg(
            units_sold=("units_sold", "sum"),
            price=("price", "mean"),
            is_promo=("is_promo", "max"),
        )
    )

    inv_q = await session.execute(
        select(
            InventorySnapshot.store_id,
            InventorySnapshot.product_id,
            InventorySnapshot.snapshot_date,
            InventorySnapshot.closing_stock,
            InventorySnapshot.stock_out_flag,
        )
    )
    inv_df = pd.DataFrame(
        inv_q.all(),
        columns=["store_id", "product_id", "date", "closing_stock", "stock_out_flag"],
    )

    ev_q = await session.execute(
        select(
            CustomerEvent.store_id,
            CustomerEvent.product_id,
            CustomerEvent.event_date,
            CustomerEvent.event_type,
            CustomerEvent.session_id,
        ).where(CustomerEvent.is_bot_suspected.is_(False))
    )
    ev_df = pd.DataFrame(
        ev_q.all(),
        columns=["store_id", "product_id", "date", "event_type", "session_id"],
    )

    panel = sales_df.merge(inv_df, on=["store_id", "product_id", "date"], how="left")
    panel["closing_stock"] = panel["closing_stock"].fillna(0).astype(int)
    panel["stock_out_flag"] = panel["stock_out_flag"].fillna(False).astype(bool)

    if not ev_df.empty:
        ev_agg = (
            ev_df.groupby(["store_id", "product_id", "date"], dropna=False)
            .agg(
                views=("event_type", lambda s: int((s == "view").sum())),
                searches=("event_type", lambda s: int((s == "search").sum())),
                oos_searches=("event_type", lambda s: int((s == "oos_search").sum())),
                notify_me=("event_type", lambda s: int((s == "notify_me").sum())),
                unavailable_pickup=("event_type", lambda s: int((s == "unavailable_pickup").sum())),
                unique_sessions=("session_id", "nunique"),
            )
            .reset_index()
        )
        panel = panel.merge(ev_agg, on=["store_id", "product_id", "date"], how="left")

    for col in ("views", "searches", "oos_searches", "notify_me", "unavailable_pickup", "unique_sessions"):
        if col not in panel.columns:
            panel[col] = 0
        else:
            panel[col] = panel[col].fillna(0).astype(int)

    return panel


def build_feature_panel(panel: pd.DataFrame) -> pd.DataFrame:
    """Compute leakage-free features per (store_id, product_id) series."""
    parts = []
    for (_, _), grp in panel.groupby(["store_id", "product_id"], sort=False):
        parts.append(build_features_for_series(grp))
    if not parts:
        return pd.DataFrame()
    return pd.concat(parts, ignore_index=True)


def build_fixed_origin_horizon_features(
    origin_rows: pd.DataFrame,
    target_date: date,
) -> pd.DataFrame:
    """
    Build prediction features for `target_date` from rows frozen at the forecast origin.
    Only deterministic calendar features (day_of_week, is_weekend, month) advance;
    all lagged/rolling demand, inventory, and signal features remain frozen at origin
    so evaluation and serving use identical information-availability assumptions.
    """
    step_df = origin_rows.copy()
    step_dt = pd.Timestamp(target_date)
    step_df["day_of_week"] = float(step_dt.dayofweek)
    step_df["is_weekend"] = float(step_dt.dayofweek >= 5)  # Saturday=5, Sunday=6
    step_df["month"] = float(step_dt.month)
    return step_df


def _evaluate_univariate_baselines(
    feat_panel: pd.DataFrame,
    horizon: int = 7,
    n_splits: int = 4,
) -> list[dict[str, Any]]:
    """Evaluate SeasonalNaive, Croston, and SBA on F0 using rolling-origin splits."""
    results = []
    for model_cls in (SeasonalNaiveForecaster, CrostonForecaster, SBAForecaster):
        all_y_true, all_y_pred, series_triples = [], [], []
        n_series = feat_panel.groupby(["store_id", "product_id"]).ngroups
        n_folds_used = 0

        for (_, _), grp in feat_panel.groupby(["store_id", "product_id"]):
            grp = grp.sort_values("date").reset_index(drop=True)
            folds = list(rolling_origin_splits(grp["date"], n_splits=n_splits, horizon=horizon))
            n_folds_used = max(n_folds_used, len(folds))
            for train_mask, test_mask in folds:
                y_tr = grp.loc[train_mask, "units_sold"].values
                y_te = grp.loc[test_mask, "units_sold"].values
                m = model_cls().fit(y_tr)
                preds = m.predict(horizon=len(y_te))
                all_y_true.append(y_te)
                all_y_pred.append(preds)
                series_triples.append((y_te, preds, y_tr))

        yt = np.concatenate(all_y_true)
        yp = np.concatenate(all_y_pred)
        w = wape(yt, yp)
        ms = per_series_mase(series_triples, seasonality=7)
        ci_l, ci_u = block_bootstrap_wape_ci(yt, yp, block_size=7, seed=settings.random_seed)
        errors = yt - yp
        err_summary = {
            "mean": round(float(np.mean(errors)), 4),
            "std": round(float(np.std(errors)), 4),
            "p10": round(float(np.percentile(errors, 10)), 4),
            "p50": round(float(np.percentile(errors, 50)), 4),
            "p90": round(float(np.percentile(errors, 90)), 4),
        }
        eval_status = "valid"
        if np.isnan(w):
            eval_status = "invalid_zero_demand"
        elif np.isnan(ms):
            eval_status = "invalid_zero_scale"
        results.append(
            {
                "model_tier": "F0",
                "model_name": model_cls.name,
                "horizon_days": horizon,
                "wape": round(float(w), 4) if not np.isnan(w) else None,
                "mase": round(float(ms), 4) if not np.isnan(ms) else None,
                "evaluation_status": eval_status,
                "ci_lower": round(ci_l, 4) if ci_l is not None else None,
                "ci_upper": round(ci_u, 4) if ci_u is not None else None,
                "n_series": n_series,
                "n_folds": n_folds_used,
                "feature_importance": {},
                "error_distribution": err_summary,
            }
        )
    return results


def _evaluate_tree_tier(
    feat_panel: pd.DataFrame,
    tier: str,
    model_cls,
    horizon: int = 7,
    n_splits: int = 4,
    seed: int = 42,
) -> tuple[dict[str, Any], Any]:
    """
    Evaluate a tree model (XGBoost/LightGBM) on a single isolated signal tier
    using fixed-origin multi-step evaluation (no test-horizon actuals leak into later steps).
    """
    allowed_cols = get_tier_features(tier)
    # Strictly slice to ONLY this tier's features + date + target (enforces zero tier mixing)
    tier_df = feat_panel[["store_id", "product_id", "date", "units_sold"] + allowed_cols].copy()

    folds = list(rolling_origin_splits(tier_df["date"], n_splits=n_splits, horizon=horizon))
    all_y_true, all_y_pred, series_triples = [], [], []

    for train_mask, test_mask in folds:
        tr_df = tier_df.loc[train_mask]
        te_df = tier_df.loc[test_mask]
        m = model_cls(tier=tier, random_state=seed)
        m.fit(tr_df[allowed_cols + ["units_sold"]], target_col="units_sold")

        # Freeze origin features at the last observed training date per (store_id, product_id)
        origin_rows = (
            tr_df.sort_values("date")
            .groupby(["store_id", "product_id"], as_index=False)
            .last()
        )
        fold_preds_parts = []
        for target_dt, grp_te in te_df.groupby("date", sort=True):
            t_date = pd.Timestamp(target_dt).date()
            step_origin = build_fixed_origin_horizon_features(origin_rows, t_date)
            merged = grp_te[["store_id", "product_id", "units_sold"]].merge(
                step_origin.drop(columns=["units_sold"], errors="ignore"),
                on=["store_id", "product_id"],
                how="inner",
            )
            if merged.empty:
                continue
            preds = m.predict(merged[allowed_cols])
            all_y_true.append(merged["units_sold"].values)
            all_y_pred.append(preds)
            fold_preds_parts.append(
                pd.DataFrame({
                    "store_id": merged["store_id"].values,
                    "product_id": merged["product_id"].values,
                    "yt": merged["units_sold"].values,
                    "yp": preds,
                })
            )
        if fold_preds_parts:
            fold_eval_df = pd.concat(fold_preds_parts, ignore_index=True)
            tr_by_series = {k: g["units_sold"].values for k, g in tr_df.groupby(["store_id", "product_id"])}
            for (sid, pid), s_grp in fold_eval_df.groupby(["store_id", "product_id"]):
                y_tr_s = tr_by_series.get((sid, pid))
                if y_tr_s is not None and len(y_tr_s) > 0:
                    series_triples.append((s_grp["yt"].values, s_grp["yp"].values, y_tr_s))

    # Fit final model on full available history for live forecasting
    final_model = model_cls(tier=tier, random_state=seed)
    final_model.fit(tier_df[allowed_cols + ["units_sold"]], target_col="units_sold")

    yt = np.concatenate(all_y_true) if all_y_true else np.array([], dtype=float)
    yp = np.concatenate(all_y_pred) if all_y_pred else np.array([], dtype=float)
    w = wape(yt, yp) if len(yt) > 0 else float("nan")
    ms = per_series_mase(series_triples, seasonality=7) if series_triples else float("nan")
    ci_l, ci_u = block_bootstrap_wape_ci(yt, yp, block_size=7, seed=seed) if len(yt) > 0 else (None, None)
    errors = yt - yp if len(yt) > 0 else np.array([0.0])
    err_summary = {
        "mean": round(float(np.mean(errors)), 4),
        "std": round(float(np.std(errors)), 4),
        "p10": round(float(np.percentile(errors, 10)), 4),
        "p50": round(float(np.percentile(errors, 50)), 4),
        "p90": round(float(np.percentile(errors, 90)), 4),
    }

    eval_status = "valid"
    if np.isnan(w):
        eval_status = "invalid_zero_demand"
    elif np.isnan(ms):
        eval_status = "invalid_zero_scale"

    metrics = {
        "model_tier": tier,
        "model_name": model_cls.name,
        "horizon_days": horizon,
        "wape": round(float(w), 4) if not np.isnan(w) else None,
        "mase": round(float(ms), 4) if not np.isnan(ms) else None,
        "evaluation_status": eval_status,
        "ci_lower": round(ci_l, 4) if ci_l is not None else None,
        "ci_upper": round(ci_u, 4) if ci_u is not None else None,
        "n_series": feat_panel.groupby(["store_id", "product_id"]).ngroups,
        "n_folds": len(folds),
        "feature_importance": final_model.feature_importance(),
        "error_distribution": err_summary,
    }
    return metrics, final_model


async def run_ml_pipeline(
    session: AsyncSession,
    tiers: list[str] | None = None,
    horizon_days: int = 7,
    run_evaluation: bool = True,
    store_ids: list[uuid.UUID] | None = None,
) -> dict[str, Any]:
    """
    Full pipeline:
    1. Load panel from DB (optionally scoped to `store_ids`)
    2. Engineer leakage-free features
    3. Evaluate baselines + XGBoost + LightGBM across requested tiers (fixed-origin multi-step)
    4. Compute relative WAPE improvement vs F0+
    5. Scope-safely persist ModelExperiment rows (append with run_id), 7-day Forecasts, and ReplenishmentRecommendations
    """
    if store_ids is not None and len(store_ids) == 0:
        return {
            "run_id": None,
            "experiments_recorded": 0,
            "forecasts_generated": 0,
            "replenishment_recommendations": 0,
            "experiments": [],
        }

    run_id = uuid.uuid4()
    selected_tiers = tiers or list(SIGNAL_TIERS)
    panel = await load_panel_dataframe(session)
    if store_ids is not None and not panel.empty:
        panel = panel[panel["store_id"].isin(store_ids)]
    if panel.empty:
        raise ValueError("No sales data found in database for the requested store scope.")

    target_store_ids = list(store_ids) if store_ids is not None else list(panel["store_id"].unique())
    is_synthetic_panel = bool(settings.data_is_synthetic)
    dataset_version = f"panel_{len(panel)}rows_{pd.to_datetime(panel['date']).max().date().isoformat()}"
    feature_version = "v2_fixed_origin"

    feat_panel = build_feature_panel(panel)
    seed = settings.random_seed
    ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)

    experiments_out: list[dict[str, Any]] = []
    trained_models: dict[tuple[str, str], Any] = {}

    if run_evaluation:
        if "F0" in selected_tiers:
            experiments_out.extend(
                _evaluate_univariate_baselines(feat_panel, horizon=horizon_days)
            )

        for tier in selected_tiers:
            for model_cls in (XGBoostForecaster, LightGBMForecaster):
                metrics, model_obj = _evaluate_tree_tier(
                    feat_panel,
                    tier=tier,
                    model_cls=model_cls,
                    horizon=horizon_days,
                    seed=seed,
                )
                experiments_out.append(metrics)
                trained_models[(tier, model_cls.name)] = model_obj
                joblib.dump(model_obj, ARTIFACT_DIR / f"{model_cls.name}_{tier}.joblib")

        # Compute relative WAPE improvement vs F0+ ONLY when both are valid
        f0_plus_wape = {
            e["model_name"]: e["wape"]
            for e in experiments_out
            if e["model_tier"] == "F0+" and e["wape"] is not None and e.get("evaluation_status") == "valid"
        }
        for e in experiments_out:
            base = f0_plus_wape.get(e["model_name"])
            if base is not None and e["wape"] is not None and e.get("evaluation_status") == "valid":
                rel = relative_wape_improvement(base, e["wape"])
                e["relative_wape_improvement"] = round(rel, 3) if rel is not None else None
            else:
                e["relative_wape_improvement"] = None

        # Append ModelExperiment rows with run_id (preserve historical experiments)
        scoped_store_id = target_store_ids[0] if store_ids is not None and len(target_store_ids) == 1 else None
        for e in experiments_out:
            session.add(
                ModelExperiment(
                    id=uuid.uuid4(),
                    run_id=run_id,
                    store_id=scoped_store_id,
                    experiment_name=f"fixed_origin_{e['model_tier']}_{e['model_name']}_{horizon_days}d",
                    model_tier=e["model_tier"],
                    model_name=e["model_name"],
                    horizon_days=e["horizon_days"],
                    wape=e["wape"],
                    mase=e["mase"],
                    relative_wape_improvement=e.get("relative_wape_improvement"),
                    ci_lower=e.get("ci_lower"),
                    ci_upper=e.get("ci_upper"),
                    cv_scheme="fixed_origin_rolling_cv",
                    random_seed=seed,
                    n_series=e["n_series"],
                    n_folds=e["n_folds"],
                    feature_importance_json=json.dumps(e["feature_importance"]),
                    error_distribution_json=json.dumps(e["error_distribution"]),
                    dataset_version=dataset_version,
                    feature_version=feature_version,
                    evaluation_status=e.get("evaluation_status", "valid"),
                    is_synthetic=is_synthetic_panel,
                )
            )
    else:
        # Load cached models if available
        for tier in selected_tiers:
            for mname in ("xgboost", "lgbm"):
                p = ARTIFACT_DIR / f"{mname}_{tier}.joblib"
                if p.exists():
                    trained_models[(tier, mname)] = joblib.load(p)

    # Generate next 7-day forecasts per (store_id, product_id) using identical fixed-origin helper
    last_date = pd.to_datetime(feat_panel["date"]).max().date()
    latest_rows = (
        feat_panel.sort_values("date")
        .groupby(["store_id", "product_id"], as_index=False)
        .last()
    )

    forecast_rows: list[Forecast] = []
    lead_demand_lookup: dict[tuple[uuid.UUID, uuid.UUID], tuple[float, float]] = {}

    for (tier, mname), model_obj in trained_models.items():
        allowed_cols = get_tier_features(tier)
        for day_offset in range(1, horizon_days + 1):
            f_date = last_date + timedelta(days=day_offset)
            step_df = build_fixed_origin_horizon_features(latest_rows, f_date)

            preds, lower, upper = model_obj.predict_with_bounds(step_df[allowed_cols])
            for idx, row in step_df.iterrows():
                p_val = round(float(preds[idx]), 2)
                forecast_rows.append(
                    Forecast(
                        id=uuid.uuid4(),
                        run_id=run_id,
                        store_id=row["store_id"],
                        product_id=row["product_id"],
                        model_tier=tier,
                        model_name=mname,
                        forecast_date=f_date,
                        forecast_origin=last_date,
                        horizon_days=horizon_days,
                        predicted_units=p_val,
                        confidence_lower=round(float(lower[idx]), 2),
                        confidence_upper=round(float(upper[idx]), 2),
                        model_version=feature_version,
                        is_synthetic=is_synthetic_panel,
                    )
                )
                if tier == "F2" and mname == "lgbm":
                    key = (row["store_id"], row["product_id"])
                    prev_sum, _ = lead_demand_lookup.get(key, (0.0, model_obj.residual_std_))
                    lead_demand_lookup[key] = (prev_sum + p_val, model_obj.residual_std_)

    # Replace ONLY forecasts and recommendations for the targeted stores (never global delete!)
    await session.execute(delete(Forecast).where(Forecast.store_id.in_(target_store_ids)))
    session.add_all(forecast_rows)

    await session.execute(
        delete(ReplenishmentRecommendation).where(ReplenishmentRecommendation.store_id.in_(target_store_ids))
    )
    sp_q = await session.execute(select(StoreProduct).where(StoreProduct.store_id.in_(target_store_ids)))
    store_products = sp_q.scalars().all()
    rec_rows: list[ReplenishmentRecommendation] = []
    rec_tier = "F2" if any(t == "F2" for t, _ in trained_models) else selected_tiers[-1]

    for sp in store_products:
        key = (sp.store_id, sp.product_id)
        if key not in lead_demand_lookup:
            rec_rows.append(
                ReplenishmentRecommendation(
                    id=uuid.uuid4(),
                    run_id=run_id,
                    store_id=sp.store_id,
                    product_id=sp.product_id,
                    model_tier=rec_tier,
                    current_stock=sp.current_stock,
                    pending_orders=sp.pending_orders,
                    lead_time_days=sp.lead_time_days,
                    forecast_demand_lead_time=None,
                    safety_stock=0.0,
                    suggested_reorder_qty=0,
                    days_of_stock_remaining=None,
                    risk_level="unavailable",
                    forecast_status="unavailable",
                    unavailable_reason=f"No trained {rec_tier} forecast available for this store-product series.",
                    explanation=(
                        "Forecast unavailable: no valid trained F2 forecast exists for this store-product pair. "
                        "No reorder quantity was fabricated."
                    ),
                    is_synthetic=is_synthetic_panel,
                )
            )
            continue

        seven_day_sum, res_std = lead_demand_lookup[key]
        daily_rate = seven_day_sum / max(1, horizon_days)
        demand_over_lead = round(daily_rate * sp.lead_time_days, 2)
        safety_stock = round(1.645 * res_std * math.sqrt(sp.lead_time_days), 2)
        raw_q = demand_over_lead + safety_stock - sp.current_stock - sp.pending_orders
        suggested_q = max(0, int(math.ceil(raw_q)))

        days_remaining = (
            round(sp.current_stock / daily_rate, 1) if daily_rate > 0.05 else 99.0
        )
        if sp.current_stock == 0:
            risk = "critical"
        elif days_remaining <= sp.lead_time_days:
            risk = "high"
        elif sp.current_stock <= sp.reorder_point:
            risk = "medium"
        else:
            risk = "ok"

        explanation = (
            f"Lead time {sp.lead_time_days}d requires {demand_over_lead:.1f} units "
            f"(+{safety_stock:.1f} safety stock @ 95% service level). "
            f"Current stock: {sp.current_stock}, pending: {sp.pending_orders}."
        )
        rec_rows.append(
            ReplenishmentRecommendation(
                id=uuid.uuid4(),
                run_id=run_id,
                store_id=sp.store_id,
                product_id=sp.product_id,
                model_tier=rec_tier,
                current_stock=sp.current_stock,
                pending_orders=sp.pending_orders,
                lead_time_days=sp.lead_time_days,
                forecast_demand_lead_time=demand_over_lead,
                safety_stock=safety_stock,
                suggested_reorder_qty=suggested_q,
                days_of_stock_remaining=days_remaining,
                risk_level=risk,
                forecast_status="available",
                unavailable_reason=None,
                explanation=explanation,
                is_synthetic=is_synthetic_panel,
            )
        )

    session.add_all(rec_rows)
    await session.commit()

    return {
        "run_id": str(run_id),
        "experiments_recorded": len(experiments_out),
        "forecasts_generated": len(forecast_rows),
        "replenishment_recommendations": len(rec_rows),
        "experiments": experiments_out,
    }


async def _main() -> None:
    from app.core.database import AsyncSessionLocal

    logging.basicConfig(level=logging.INFO)
    async with AsyncSessionLocal() as session:
        res = await run_ml_pipeline(session)
        print(
            f"ML Pipeline complete [SYNTHETIC]: experiments={res['experiments_recorded']}, "
            f"forecasts={res['forecasts_generated']}, "
            f"replenishment={res['replenishment_recommendations']}"
        )
        for e in res["experiments"]:
            print(
                f"  {e['model_tier']:4s} | {e['model_name']:15s} | "
                f"WAPE={e['wape']:6.2f}% | MASE={e['mase']:5.3f} | "
                f"vs_F0+={e.get('relative_wape_improvement')}"
            )


if __name__ == "__main__":
    import asyncio

    asyncio.run(_main())
