"""Leakage-free feature engineering for daily retail sales forecasting."""
from __future__ import annotations

import numpy as np
import pandas as pd

LAG_DAYS = (1, 7, 14, 28)
ROLL_WINDOWS = (7, 14, 28)

NUMERIC_FEATURES = [
    "dow_sin",
    "dow_cos",
    "doy_sin",
    "doy_cos",
    "is_weekend",
    "is_payday",
    "promotion",
    "unit_price",
    "trend_idx",
    "lag_1",
    "lag_7",
    "lag_14",
    "lag_28",
    "roll_mean_7",
    "roll_mean_14",
    "roll_mean_28",
    "roll_std_7",
]

CATEGORICAL_FEATURES = ["product_code", "store_name"]
ALL_FEATURES = CATEGORICAL_FEATURES + NUMERIC_FEATURES


def add_calendar_features(df: pd.DataFrame, origin_date: pd.Timestamp) -> pd.DataFrame:
    out = df.copy()
    dt = pd.to_datetime(out["sale_date"])
    dow = dt.dt.day_of_week.to_numpy(dtype=float)
    doy = dt.dt.day_of_year.to_numpy(dtype=float)
    dom = dt.dt.day.to_numpy(dtype=int)

    out["dow_sin"] = np.sin(2.0 * np.pi * dow / 7.0)
    out["dow_cos"] = np.cos(2.0 * np.pi * dow / 7.0)
    out["doy_sin"] = np.sin(2.0 * np.pi * doy / 365.25)
    out["doy_cos"] = np.cos(2.0 * np.pi * doy / 365.25)
    out["is_weekend"] = (dow >= 4).astype(float)
    out["is_payday"] = ((dom >= 27) | (dom <= 3)).astype(float)
    out["trend_idx"] = (dt - origin_date).dt.days.to_numpy(dtype=float)
    return out


def reindex_daily_panel(sales_df: pd.DataFrame) -> pd.DataFrame:
    """Fill missing calendar days per (product_code, store_name) with zero quantity and forward-filled price."""
    if sales_df.empty:
        return sales_df.copy()

    df = sales_df.copy()
    df["sale_date"] = pd.to_datetime(df["sale_date"])
    panels: list[pd.DataFrame] = []
    for (pcode, sname), grp in df.groupby(["product_code", "store_name"], sort=True):
        grp = grp.sort_values("sale_date")
        full_dates = pd.date_range(grp["sale_date"].min(), grp["sale_date"].max(), freq="D")
        aligned = (
            grp.set_index("sale_date")
            .reindex(full_dates)
            .rename_axis("sale_date")
            .reset_index()
        )
        aligned["product_code"] = pcode
        aligned["store_name"] = sname
        aligned["quantity"] = aligned["quantity"].fillna(0.0).astype(float)
        aligned["promotion"] = aligned["promotion"].fillna(0).astype(float)
        aligned["unit_price"] = aligned["unit_price"].ffill().bfill().astype(float)
        if "product_name" in grp.columns:
            aligned["product_name"] = aligned["product_name"].ffill().bfill()
        if "category" in grp.columns:
            aligned["category"] = aligned["category"].ffill().bfill()
        panels.append(aligned)

    panel = pd.concat(panels, ignore_index=True)
    return panel.sort_values(["product_code", "store_name", "sale_date"]).reset_index(drop=True)


def build_feature_matrix(
    sales_df: pd.DataFrame,
    origin_date: pd.Timestamp | None = None,
    drop_na_lags: bool = True,
) -> tuple[pd.DataFrame, pd.Timestamp]:
    """Build strictly causal lag and rolling features (shifted by 1 day before rolling)."""
    panel = reindex_daily_panel(sales_df)
    if origin_date is None:
        origin_date = pd.to_datetime(panel["sale_date"]).min()

    panel = add_calendar_features(panel, origin_date)

    # All lags and rolling aggregations use strictly past observations (shift(1) first)
    grp = panel.groupby(["product_code", "store_name"], sort=False)["quantity"]
    for lag in LAG_DAYS:
        panel[f"lag_{lag}"] = grp.shift(lag)

    shifted = grp.shift(1)
    for w in ROLL_WINDOWS:
        panel[f"roll_mean_{w}"] = shifted.groupby([panel["product_code"], panel["store_name"]]).transform(
            lambda s, win=w: s.rolling(win, min_periods=1).mean()
        )
    panel["roll_std_7"] = shifted.groupby([panel["product_code"], panel["store_name"]]).transform(
        lambda s: s.rolling(7, min_periods=2).std()
    ).fillna(0.0)

    if drop_na_lags:
        panel = panel.dropna(subset=[f"lag_{max(LAG_DAYS)}"]).reset_index(drop=True)
    return panel, origin_date


def build_single_step_row(
    target_date: pd.Timestamp,
    product_code: str,
    store_name: str,
    history_values: list[float],
    unit_price: float,
    promotion: float,
    origin_date: pd.Timestamp,
) -> pd.DataFrame:
    """Create a 1-row feature dataframe for recursive multi-step forecasting."""
    dow = float(target_date.day_of_week)
    doy = float(target_date.day_of_year)
    dom = int(target_date.day)

    def _lag(k: int) -> float:
        return float(history_values[-k]) if len(history_values) >= k else float(np.mean(history_values))

    def _roll_mean(w: int) -> float:
        window = history_values[-w:] if len(history_values) >= w else history_values
        return float(np.mean(window))

    window7 = history_values[-7:] if len(history_values) >= 7 else history_values
    roll_std_7 = float(np.std(window7, ddof=1)) if len(window7) >= 2 else 0.0

    row = {
        "product_code": product_code,
        "store_name": store_name,
        "dow_sin": float(np.sin(2.0 * np.pi * dow / 7.0)),
        "dow_cos": float(np.cos(2.0 * np.pi * dow / 7.0)),
        "doy_sin": float(np.sin(2.0 * np.pi * doy / 365.25)),
        "doy_cos": float(np.cos(2.0 * np.pi * doy / 365.25)),
        "is_weekend": float(dow >= 4),
        "is_payday": float(dom >= 27 or dom <= 3),
        "promotion": float(promotion),
        "unit_price": float(unit_price),
        "trend_idx": float((target_date - origin_date).days),
        "lag_1": _lag(1),
        "lag_7": _lag(7),
        "lag_14": _lag(14),
        "lag_28": _lag(28),
        "roll_mean_7": _roll_mean(7),
        "roll_mean_14": _roll_mean(14),
        "roll_mean_28": _roll_mean(28),
        "roll_std_7": roll_std_7,
    }
    return pd.DataFrame([row])[ALL_FEATURES]
