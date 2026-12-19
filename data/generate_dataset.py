"""Generate reproducible synthetic retail sales datasets for PrevVentes API."""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 20261219

# Catalog: (code, name, category, base_price_mad, base_daily_qty, trend_pct_2y, season_amp, season_phase_days, promo_uplift)
PRODUCTS = [
    ("PRD-001", "Huile d'olive bio 1L", "Alimentation", 92.0, 26.0, 0.14, 0.18, 15, 0.35),
    ("PRD-002", "Cafe arabica moulu 250g", "Alimentation", 48.0, 42.0, 0.10, 0.14, 30, 0.30),
    ("PRD-003", "Pack eau minerale 6x1.5L", "Boissons", 27.0, 68.0, 0.16, 0.30, 195, 0.28),
    ("PRD-004", "Jus d'orange presse 1L", "Boissons", 22.0, 46.0, 0.12, 0.26, 200, 0.32),
    ("PRD-005", "Lessive liquide 3L", "Entretien", 74.0, 19.0, 0.08, 0.09, 90, 0.40),
    ("PRD-006", "Gel douche agrumes 500ml", "Hygiene", 39.0, 31.0, 0.11, 0.15, 185, 0.33),
]

# Store multipliers (fictional sites, no real business/personal data)
STORES = [
    ("Magasin-Nord", 1.18),
    ("Magasin-Centre", 1.35),
    ("Magasin-Sud", 0.86),
]

# Day-of-week multipliers (Monday=0 ... Sunday=6)
DOW_MULT = np.array([0.88, 0.90, 0.95, 1.00, 1.16, 1.30, 1.14])


def build_clean_dataset(
    start_date: str = "2024-12-01",
    num_days: int = 730,
    seed: int = SEED,
) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    dates = pd.date_range(start=start_date, periods=num_days, freq="D")
    day_idx = np.arange(num_days)
    doy = dates.day_of_year.to_numpy()
    dow = dates.day_of_week.to_numpy()

    # Fixed 10-day promotional windows across 24 months
    promo_windows = [
        (40, 50),
        (115, 125),
        (210, 222),
        (325, 338),
        (405, 415),
        (510, 520),
        (600, 612),
        (690, 700),
    ]
    is_promo = np.zeros(num_days, dtype=bool)
    for s, e in promo_windows:
        if s < num_days:
            is_promo[s : min(e, num_days)] = True

    rows: list[dict] = []
    for code, name, category, base_price, base_qty, trend, amp, phase, uplift in PRODUCTS:
        for store_name, store_mult in STORES:
            store_shift = rng.normal(0.0, 0.03)
            trend_curve = 1.0 + trend * (day_idx / max(num_days - 1, 1))
            season_curve = 1.0 + amp * np.cos(2.0 * np.pi * (doy - phase) / 365.25)
            dow_curve = DOW_MULT[dow]
            promo_curve = np.where(is_promo, 1.0 + uplift, 1.0)

            # End-of-month payday bump
            dom = dates.day.to_numpy()
            payday_curve = np.where((dom >= 27) | (dom <= 3), 1.08, 1.0)

            mu = base_qty * (store_mult + store_shift) * trend_curve * season_curve * dow_curve * promo_curve * payday_curve
            mu = np.clip(mu, 1.0, None)
            qty = rng.poisson(mu).astype(int)

            # Mild noise + occasional promotional discount (-10%)
            price_noise = rng.normal(1.0, 0.015, size=num_days)
            promo_disc = np.where(is_promo, 0.90, 1.0)
            prices = np.round(base_price * price_noise * promo_disc, 2)

            for i in range(num_days):
                rows.append(
                    {
                        "date": dates[i].strftime("%Y-%m-%d"),
                        "produit": code,
                        "nom_produit": name,
                        "categorie": category,
                        "quantite": int(qty[i]),
                        "prix": float(prices[i]),
                        "magasin": store_name,
                        "promotion": int(is_promo[i]),
                    }
                )

    df = pd.DataFrame(rows)
    df = df.sort_values(["date", "magasin", "produit"]).reset_index(drop=True)
    return df


def build_stock_snapshot(df: pd.DataFrame, seed: int = SEED + 7) -> pd.DataFrame:
    """Create a fictional current inventory snapshot sized to trigger mixed alert levels."""
    rng = np.random.default_rng(seed)
    recent = df[df["date"] >= (pd.to_datetime(df["date"]).max() - pd.Timedelta(days=29)).strftime("%Y-%m-%d")]
    avg_daily = (
        recent.groupby(["produit", "nom_produit", "categorie", "magasin"], as_index=False)["quantite"]
        .mean()
        .rename(columns={"quantite": "ventes_moy_j"})
    )
    # Assign deterministic coverage days across items: some critical (<7d), some warning (7-14d), rest healthy (20-35d)
    target_days = [4, 6, 9, 12, 22, 28, 3, 11, 25, 5, 13, 30, 8, 19, 34, 6, 14, 26]
    rows = []
    for idx, row in avg_daily.iterrows():
        days_cov = target_days[idx % len(target_days)]
        jitter = rng.uniform(0.95, 1.05)
        stock_qty = max(10, int(round(row["ventes_moy_j"] * days_cov * jitter)))
        rows.append(
            {
                "produit": row["produit"],
                "nom_produit": row["nom_produit"],
                "magasin": row["magasin"],
                "stock_actuel": stock_qty,
                "delai_reappro_jours": 5 if row["categorie"] in ("Boissons", "Alimentation") else 7,
            }
        )
    return pd.DataFrame(rows)


def build_invalid_dataset(df: pd.DataFrame) -> pd.DataFrame:
    """Deliberately malformed CSV rows to demonstrate server-side validation rules."""
    sample = df.head(12).copy().astype(object)
    # Inject bad date
    sample.loc[1, "date"] = "2026-13-45"
    # Inject negative quantity
    sample.loc[2, "quantite"] = -8
    # Inject non-numeric price
    sample.loc[3, "prix"] = "abc"
    # Inject missing product code
    sample.loc[4, "produit"] = ""
    # Inject negative price
    sample.loc[5, "prix"] = -15.5
    # Inject duplicate row (copy row 0 into row 6)
    sample.loc[6] = sample.loc[0]
    # Inject missing date
    sample.loc[7, "date"] = ""
    return sample


def build_short_dataset(df: pd.DataFrame) -> pd.DataFrame:
    """Short 10-day dataset to trigger insufficient-history guard."""
    last_dates = sorted(df["date"].unique())[-10:]
    return df[(df["date"].isin(last_dates)) & (df["produit"] == "PRD-001") & (df["magasin"] == "Magasin-Centre")].copy()


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate synthetic demo sales datasets.")
    parser.add_argument("--out-dir", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    out_dir: Path = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    clean = build_clean_dataset()
    clean.to_csv(out_dir / "ventes_demo.csv", index=False, encoding="utf-8")

    stocks = build_stock_snapshot(clean)
    stocks.to_csv(out_dir / "stocks_demo.csv", index=False, encoding="utf-8")

    invalid = build_invalid_dataset(clean)
    invalid.to_csv(out_dir / "ventes_invalide.csv", index=False, encoding="utf-8")

    short = build_short_dataset(clean)
    short.to_csv(out_dir / "ventes_court.csv", index=False, encoding="utf-8")

    print(
        f"Generated ventes_demo.csv ({len(clean)} rows), "
        f"stocks_demo.csv ({len(stocks)} rows), "
        f"ventes_invalide.csv ({len(invalid)} rows), "
        f"ventes_court.csv ({len(short)} rows)."
    )


if __name__ == "__main__":
    main()
