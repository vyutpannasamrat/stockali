"""Croston's method for intermittent demand forecasting."""
import numpy as np


class CrostonForecaster:
    """
    Classic Croston (1972) intermittent demand forecaster.
    Separately smooths non-zero demand size (z) and inter-demand interval (p).
    """

    name = "croston"

    def __init__(self, alpha: float = 0.2) -> None:
        if not 0 < alpha <= 1:
            raise ValueError("alpha must be in (0, 1].")
        self.alpha = alpha
        self.level_: float = 0.0

    def fit(self, y_train: np.ndarray) -> "CrostonForecaster":
        arr = np.asarray(y_train, dtype=float)
        nz_idx = np.where(arr > 0)[0]
        if len(nz_idx) == 0:
            self.level_ = 0.0
            return self

        first_idx = int(nz_idx[0])
        z = float(arr[first_idx])
        p = float(first_idx + 1) if first_idx > 0 else 1.0
        q = 1

        for val in arr[first_idx + 1 :]:
            if val > 0:
                z = self.alpha * float(val) + (1.0 - self.alpha) * z
                p = self.alpha * float(q) + (1.0 - self.alpha) * p
                q = 1
            else:
                q += 1

        self.level_ = max(0.0, z / max(p, 1e-6))
        return self

    def predict(self, horizon: int = 7) -> np.ndarray:
        return np.full(horizon, self.level_, dtype=float)
