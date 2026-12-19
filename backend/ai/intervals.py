"""Empirical residual-based prediction intervals for daily demand forecasts."""
from __future__ import annotations

import math

import numpy as np


def compute_residual_quantiles(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    """Compute signed empirical residual quantiles (y_true - y_pred) on holdout data."""
    residuals = np.asarray(y_true, dtype=float) - np.asarray(y_pred, dtype=float)
    if residuals.size == 0:
        return {"q025": 0.0, "q10": 0.0, "q50": 0.0, "q90": 0.0, "q975": 0.0, "std": 0.0}
    return {
        "q025": float(np.quantile(residuals, 0.025)),
        "q10": float(np.quantile(residuals, 0.10)),
        "q50": float(np.quantile(residuals, 0.50)),
        "q90": float(np.quantile(residuals, 0.90)),
        "q975": float(np.quantile(residuals, 0.975)),
        "std": float(np.std(residuals)),
    }


def interval_bounds(point_pred: float, step_ahead: int, quantiles: dict[str, float]) -> dict[str, float]:
    """Scale empirical error spread smoothly with forecast step and clip lower bound at 0."""
    # Step 1 uses empirical 1-day holdout band; beyond 1 week widens moderately (capped)
    scale = 1.0 + 0.18 * math.log1p(max(step_ahead - 1, 0))
    q10 = float(quantiles.get("q10", -point_pred * 0.15))
    q90 = float(quantiles.get("q90", point_pred * 0.15))
    q025 = float(quantiles.get("q025", -point_pred * 0.25))
    q975 = float(quantiles.get("q975", point_pred * 0.25))

    return {
        "lower_80": round(max(0.0, point_pred + q10 * scale), 2),
        "upper_80": round(max(0.0, point_pred + q90 * scale), 2),
        "lower_95": round(max(0.0, point_pred + q025 * scale), 2),
        "upper_95": round(max(0.0, point_pred + q975 * scale), 2),
    }
