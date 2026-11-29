"""Seasonal Naive baseline forecaster (weekly seasonality = 7)."""
import numpy as np


class SeasonalNaiveForecaster:
    """Predicts future horizon by repeating the last observed seasonal cycle."""

    name = "seasonal_naive"

    def __init__(self, seasonality: int = 7) -> None:
        self.seasonality = seasonality
        self._tail: np.ndarray = np.array([0.0])

    def fit(self, y_train: np.ndarray) -> "SeasonalNaiveForecaster":
        arr = np.asarray(y_train, dtype=float)
        if len(arr) == 0:
            self._tail = np.array([0.0])
        elif len(arr) < self.seasonality:
            self._tail = arr.copy()
        else:
            self._tail = arr[-self.seasonality :].copy()
        return self

    def predict(self, horizon: int = 7) -> np.ndarray:
        idx = np.arange(horizon) % len(self._tail)
        return np.clip(self._tail[idx], 0.0, None)
