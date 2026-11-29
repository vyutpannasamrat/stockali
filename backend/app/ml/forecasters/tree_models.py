"""XGBoost and LightGBM global forecasters with strict signal-tier isolation."""
import numpy as np
import pandas as pd
import xgboost as xgb
import lightgbm as lgb

from app.ml.features import get_tier_features, validate_tier_features


class BaseTreeForecaster:
    """Global panel forecaster enforcing signal-tier feature isolation."""

    name: str = "base_tree"

    def __init__(self, tier: str, random_state: int = 42) -> None:
        self.tier = tier
        self.random_state = random_state
        self.features = get_tier_features(tier)
        self.model = None
        self.residual_std_: float = 1.0

    def _prepare_X(self, df: pd.DataFrame) -> pd.DataFrame:
        validate_tier_features(self.tier, list(df.columns))
        return df[self.features].fillna(0.0).astype(float)

    def fit(self, df_train: pd.DataFrame, target_col: str = "units_sold") -> "BaseTreeForecaster":
        X = self._prepare_X(df_train)
        y = df_train[target_col].astype(float).values
        self.model.fit(X, y)
        preds = np.clip(self.model.predict(X), 0.0, None)
        self.residual_std_ = float(np.std(y - preds)) if len(y) > 1 else 1.0
        return self

    def predict(self, df_test: pd.DataFrame) -> np.ndarray:
        X = self._prepare_X(df_test)
        preds = self.model.predict(X)
        return np.clip(preds, 0.0, None)

    def predict_with_bounds(
        self, df_test: pd.DataFrame, z: float = 1.645
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Return (point_pred, lower_90, upper_90) — heuristic residual interval."""
        preds = self.predict(df_test)
        margin = z * self.residual_std_
        lower = np.clip(preds - margin, 0.0, None)
        upper = np.clip(preds + margin, 0.0, None)
        return preds, lower, upper

    def feature_importance(self) -> dict[str, float]:
        if self.model is None or not hasattr(self.model, "feature_importances_"):
            return {}
        importances = self.model.feature_importances_
        total = float(np.sum(importances)) or 1.0
        pairs = {
            feat: round(float(imp) / total, 4)
            for feat, imp in zip(self.features, importances)
        }
        return dict(sorted(pairs.items(), key=lambda kv: kv[1], reverse=True))


class XGBoostForecaster(BaseTreeForecaster):
    name = "xgboost"

    def __init__(self, tier: str, random_state: int = 42) -> None:
        super().__init__(tier=tier, random_state=random_state)
        self.model = xgb.XGBRegressor(
            n_estimators=180,
            max_depth=5,
            learning_rate=0.06,
            subsample=0.8,
            colsample_bytree=0.8,
            random_state=random_state,
            n_jobs=2,
            objective="reg:squarederror",
        )


class LightGBMForecaster(BaseTreeForecaster):
    name = "lgbm"

    def __init__(self, tier: str, random_state: int = 42) -> None:
        super().__init__(tier=tier, random_state=random_state)
        self.model = lgb.LGBMRegressor(
            n_estimators=180,
            max_depth=5,
            learning_rate=0.06,
            subsample=0.8,
            colsample_bytree=0.8,
            random_state=random_state,
            n_jobs=2,
            verbose=-1,
        )
