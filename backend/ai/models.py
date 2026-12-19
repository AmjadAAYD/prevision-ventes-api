"""Baseline and scikit-learn regression models for sales forecasting."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, StandardScaler

from backend.ai.features import CATEGORICAL_FEATURES, NUMERIC_FEATURES


@dataclass
class BaselineModel:
    """Stateless baseline reading directly from a causal lag/rolling feature."""
    name: str
    feature_col: str

    def fit(self, X: pd.DataFrame, y: np.ndarray) -> "BaselineModel":
        return self

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        return np.clip(X[self.feature_col].to_numpy(dtype=float), 0.0, None)


MODEL_LABELS = {
    "naive_s7": "Naive saisonniere (J-7)",
    "moving_avg_7": "Moyenne mobile (7j)",
    "ridge": "Regression Ridge",
    "random_forest": "Random Forest Regressor",
    "hist_gb": "HistGradientBoosting Regressor",
}


def build_candidate_models(random_state: int = 42) -> dict[str, Any]:
    ridge_pipe = Pipeline(
        steps=[
            (
                "prep",
                ColumnTransformer(
                    transformers=[
                        ("cat", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL_FEATURES),
                        ("num", StandardScaler(), NUMERIC_FEATURES),
                    ]
                ),
            ),
            ("reg", Ridge(alpha=2.0)),
        ]
    )

    rf_pipe = Pipeline(
        steps=[
            (
                "prep",
                ColumnTransformer(
                    transformers=[
                        ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CATEGORICAL_FEATURES),
                        ("num", "passthrough", NUMERIC_FEATURES),
                    ]
                ),
            ),
            (
                "reg",
                RandomForestRegressor(
                    n_estimators=160,
                    max_depth=14,
                    min_samples_leaf=3,
                    random_state=random_state,
                    n_jobs=-1,
                ),
            ),
        ]
    )

    hgb_pipe = Pipeline(
        steps=[
            (
                "prep",
                ColumnTransformer(
                    transformers=[
                        (
                            "cat",
                            OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1),
                            CATEGORICAL_FEATURES,
                        ),
                        ("num", "passthrough", NUMERIC_FEATURES),
                    ]
                ),
            ),
            (
                "reg",
                HistGradientBoostingRegressor(
                    max_iter=220,
                    learning_rate=0.06,
                    max_depth=7,
                    min_samples_leaf=15,
                    random_state=random_state,
                ),
            ),
        ]
    )

    return {
        "naive_s7": BaselineModel(name="naive_s7", feature_col="lag_7"),
        "moving_avg_7": BaselineModel(name="moving_avg_7", feature_col="roll_mean_7"),
        "ridge": ridge_pipe,
        "random_forest": rf_pipe,
        "hist_gb": hgb_pipe,
    }
