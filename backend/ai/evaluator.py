"""Chronological model evaluation and recursive multi-step forecasting engine."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

from backend.ai.features import ALL_FEATURES, build_feature_matrix, build_single_step_row
from backend.ai.intervals import compute_residual_quantiles, interval_bounds
from backend.ai.models import MODEL_LABELS, build_candidate_models


def compute_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    yt = np.asarray(y_true, dtype=float)
    yp = np.clip(np.asarray(y_pred, dtype=float), 0.0, None)
    mae = float(mean_absolute_error(yt, yp))
    rmse = float(np.sqrt(mean_squared_error(yt, yp)))
    denom = float(np.sum(np.abs(yt)))
    wape = float((np.sum(np.abs(yt - yp)) / denom) * 100.0) if denom > 0 else 0.0
    r2 = float(r2_score(yt, yp)) if len(yt) >= 2 and float(np.var(yt)) > 0 else 0.0
    return {
        "mae": round(mae, 4),
        "rmse": round(rmse, 4),
        "wape": round(wape, 2),
        "r2": round(r2, 4),
    }


@dataclass
class EvaluationBundle:
    best_model_name: str
    origin_date_iso: str
    split_info: dict[str, Any]
    results: list[dict[str, Any]]
    fitted_models: dict[str, Any]
    best_full_model: Any
    best_quantiles: dict[str, float]


def evaluate_and_train(sales_df: pd.DataFrame, test_horizon_days: int = 90) -> EvaluationBundle:
    """Strictly chronological split: train strictly before test, compare baselines vs ML."""
    feat_df, origin_date = build_feature_matrix(sales_df, drop_na_lags=True)
    if feat_df.empty:
        raise ValueError("Historique insuffisant apres calcul des lags (minimum 29 jours requis).")

    unique_dates = sorted(feat_df["sale_date"].unique())
    if len(unique_dates) < 14:
        raise ValueError("Pas assez de jours disponibles pour une evaluation chronologique fiable.")

    # Reserve at most 25% of dates if dataset is shorter than 4 * test_horizon_days
    effective_test_days = min(test_horizon_days, max(7, len(unique_dates) // 4))
    split_idx = len(unique_dates) - effective_test_days
    cutoff_date = unique_dates[split_idx]

    train_df = feat_df[feat_df["sale_date"] < cutoff_date].copy()
    test_df = feat_df[feat_df["sale_date"] >= cutoff_date].copy()

    if train_df.empty or test_df.empty:
        raise ValueError("Decoupage chronologique invalide (train ou test vide).")

    X_train = train_df[ALL_FEATURES]
    y_train = train_df["quantity"].to_numpy(dtype=float)
    X_test = test_df[ALL_FEATURES]
    y_test = test_df["quantity"].to_numpy(dtype=float)

    candidates = build_candidate_models(random_state=42)
    results: list[dict[str, Any]] = []
    fitted_models: dict[str, Any] = {}

    for name, model in candidates.items():
        model.fit(X_train, y_train)
        preds = np.clip(model.predict(X_test), 0.0, None)
        metrics = compute_metrics(y_test, preds)
        quantiles = compute_residual_quantiles(y_test, preds)

        per_product: dict[str, dict[str, float]] = {}
        tmp = test_df[["product_code"]].copy()
        tmp["y_true"] = y_test
        tmp["y_pred"] = preds
        for pcode, grp in tmp.groupby("product_code", sort=True):
            per_product[str(pcode)] = compute_metrics(
                grp["y_true"].to_numpy(), grp["y_pred"].to_numpy()
            )

        # Sample of actual vs predicted (aggregated daily across products/stores) for charts
        daily_cmp = test_df[["sale_date", "product_code", "store_name"]].copy()
        daily_cmp["y_true"] = y_test
        daily_cmp["y_pred"] = preds
        agg = (
            daily_cmp.groupby("sale_date", as_index=False)[["y_true", "y_pred"]]
            .sum()
            .sort_values("sale_date")
        )
        sample_series = [
            {
                "date": pd.Timestamp(r["sale_date"]).strftime("%Y-%m-%d"),
                "reel": round(float(r["y_true"]), 2),
                "predit": round(float(r["y_pred"]), 2),
            }
            for _, r in agg.iterrows()
        ]

        results.append(
            {
                "model_name": name,
                "label": MODEL_LABELS.get(name, name),
                "is_baseline": name in ("naive_s7", "moving_avg_7"),
                "metrics": metrics,
                "per_product": per_product,
                "residual_quantiles": quantiles,
                "test_series_total": sample_series,
            }
        )
        fitted_models[name] = model

    # Rank strictly by lowest RMSE (tie-breaker: lowest MAE)
    results.sort(key=lambda r: (r["metrics"]["rmse"], r["metrics"]["mae"]))
    best_name = results[0]["model_name"]
    best_quantiles = results[0]["residual_quantiles"]

    # Refit winning architecture on full available feature set for forward forecasting
    full_candidates = build_candidate_models(random_state=42)
    best_full_model = full_candidates[best_name]
    best_full_model.fit(feat_df[ALL_FEATURES], feat_df["quantity"].to_numpy(dtype=float))

    split_info = {
        "train_start": pd.Timestamp(train_df["sale_date"].min()).strftime("%Y-%m-%d"),
        "train_end": pd.Timestamp(train_df["sale_date"].max()).strftime("%Y-%m-%d"),
        "test_start": pd.Timestamp(test_df["sale_date"].min()).strftime("%Y-%m-%d"),
        "test_end": pd.Timestamp(test_df["sale_date"].max()).strftime("%Y-%m-%d"),
        "train_rows": int(len(train_df)),
        "test_rows": int(len(test_df)),
        "test_days": int(effective_test_days),
        "origin_date": origin_date.strftime("%Y-%m-%d"),
    }

    return EvaluationBundle(
        best_model_name=best_name,
        origin_date_iso=origin_date.strftime("%Y-%m-%d"),
        split_info=split_info,
        results=results,
        fitted_models=fitted_models,
        best_full_model=best_full_model,
        best_quantiles=best_quantiles,
    )


SCENARIO_MULTIPLIERS = {
    "conservateur": 0.90,
    "central": 1.00,
    "optimiste": 1.12,
}


def forecast_series(
    model: Any,
    origin_date_iso: str,
    product_code: str,
    store_name: str,
    series_df: pd.DataFrame,
    horizon_days: int,
    quantiles: dict[str, float],
    scenario: str = "central",
    promo_multiplier: float = 1.0,
    planned_promo: bool = False,
) -> list[dict[str, Any]]:
    """Recursive multi-step daily forecast using only past actuals + prior step predictions."""
    origin_date = pd.to_datetime(origin_date_iso)
    df = series_df.copy()
    df["sale_date"] = pd.to_datetime(df["sale_date"])
    df = df.sort_values("sale_date")

    full_dates = pd.date_range(df["sale_date"].min(), df["sale_date"].max(), freq="D")
    aligned = df.set_index("sale_date").reindex(full_dates)
    history = aligned["quantity"].fillna(0.0).astype(float).tolist()
    last_date = full_dates[-1]
    recent_price = float(aligned["unit_price"].ffill().bfill().iloc[-14:].mean())

    scenario_mult = SCENARIO_MULTIPLIERS.get(scenario, 1.0)
    combined_mult = scenario_mult * float(promo_multiplier)

    points: list[dict[str, Any]] = []
    for step in range(1, horizon_days + 1):
        target_date = last_date + pd.Timedelta(days=step)
        promo_flag = 1.0 if planned_promo else 0.0
        row = build_single_step_row(
            target_date=target_date,
            product_code=product_code,
            store_name=store_name,
            history_values=history,
            unit_price=recent_price * (0.90 if planned_promo else 1.0),
            promotion=promo_flag,
            origin_date=origin_date,
        )
        base_pred = max(0.0, float(model.predict(row)[0]))
        adj_pred = max(0.0, base_pred * combined_mult)

        # Feed the adjusted recursive prediction back into history for subsequent lags
        history.append(base_pred)

        bounds = interval_bounds(adj_pred, step, quantiles)
        eff_price = recent_price * (0.90 if planned_promo else 1.0)
        points.append(
            {
                "date": target_date.strftime("%Y-%m-%d"),
                "quantite_prevue": round(adj_pred, 2),
                "chiffre_affaires_prevu": round(adj_pred * eff_price, 2),
                "prix_reference": round(eff_price, 2),
                "lower_80": bounds["lower_80"],
                "upper_80": bounds["upper_80"],
                "lower_95": bounds["lower_95"],
                "upper_95": bounds["upper_95"],
            }
        )
    return points
