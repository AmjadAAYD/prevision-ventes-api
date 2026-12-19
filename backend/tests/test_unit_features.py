"""Unit tests for leakage-free feature engineering and intervals."""
from __future__ import annotations

import numpy as np
import pandas as pd

from backend.ai.features import build_feature_matrix, reindex_daily_panel
from backend.ai.intervals import compute_residual_quantiles, interval_bounds


def _sample_sales(days: int = 60) -> pd.DataFrame:
    dates = pd.date_range("2026-01-01", periods=days, freq="D")
    return pd.DataFrame(
        {
            "sale_date": dates,
            "product_code": "PRD-001",
            "store_name": "Magasin-Nord",
            "quantity": np.arange(1, days + 1, dtype=float),
            "unit_price": 50.0,
            "promotion": 0,
        }
    )


def test_reindex_fills_missing_days_with_zero():
    df = _sample_sales(10).drop(index=[3, 4])
    panel = reindex_daily_panel(df)
    assert len(panel) == 10
    assert panel.loc[3, "quantity"] == 0.0
    assert panel.loc[4, "quantity"] == 0.0
    assert panel.loc[3, "unit_price"] == 50.0


def test_rolling_features_are_strictly_causal():
    df = _sample_sales(45)
    # Spike the very last day and verify earlier rolling/lag values do not change
    df_mod = df.copy()
    df_mod.loc[df_mod.index[-1], "quantity"] = 99999.0

    feat_a, _ = build_feature_matrix(df, drop_na_lags=True)
    feat_b, _ = build_feature_matrix(df_mod, drop_na_lags=True)

    # Second-to-last row must be completely unchanged
    pd.testing.assert_series_equal(feat_a.iloc[-2], feat_b.iloc[-2])

    # Even on the last row itself, lag_1 and roll_mean_7 must NOT see 99999
    assert feat_b.iloc[-1]["lag_1"] == feat_a.iloc[-1]["lag_1"]
    assert feat_b.iloc[-1]["roll_mean_7"] == feat_a.iloc[-1]["roll_mean_7"]


def test_interval_bounds_non_negative_and_ordered():
    y_true = np.array([10, 12, 15, 20, 18, 25, 30], dtype=float)
    y_pred = np.array([11, 13, 14, 18, 19, 22, 28], dtype=float)
    q = compute_residual_quantiles(y_true, y_pred)
    b1 = interval_bounds(2.0, step_ahead=1, quantiles=q)
    b30 = interval_bounds(20.0, step_ahead=30, quantiles=q)
    assert b1["lower_95"] >= 0.0
    assert b1["lower_95"] <= b1["lower_80"] <= b1["upper_80"] <= b1["upper_95"]
    assert (b30["upper_95"] - b30["lower_95"]) >= (b1["upper_95"] - b1["lower_95"])
