"""Syntetos-Boylan Approximation (SBA) for intermittent demand."""
import numpy as np

from app.ml.forecasters.croston import CrostonForecaster


class SBAForecaster(CrostonForecaster):
    """
    Syntetos-Boylan Approximation (2005): bias-corrected Croston's method.
    Applies factor (1 - alpha / 2) to correct Croston's positive inversion bias.
    """

    name = "sba"

    def fit(self, y_train: np.ndarray) -> "SBAForecaster":
        super().fit(y_train)
        self.level_ = max(0.0, self.level_ * (1.0 - self.alpha / 2.0))
        return self
