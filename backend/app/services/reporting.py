"""Sales aggregation and CSV export services."""
from __future__ import annotations

import csv
import io
from datetime import date
from typing import Any

import pandas as pd
from sqlalchemy.orm import Session

from backend.repositories.sales_repo import load_sales_dataframe


def build_sales_report(
    db: Session,
    *,
    date_from: date | None = None,
    date_to: date | None = None,
    store_name: str | None = None,
    category: str | None = None,
) -> dict[str, Any]:
    df = load_sales_dataframe(db, store_name=store_name, date_from=date_from, date_to=date_to)
    if category and not df.empty:
        df = df[df["category"] == category].copy()

    if df.empty:
        return {
            "kpis": {
                "total_lignes": 0,
                "total_quantite": 0,
                "total_ca_mad": 0.0,
                "panier_moyen_unite_mad": 0.0,
                "nb_produits": 0,
                "nb_magasins": 0,
            },
            "par_mois": [],
            "par_produit": [],
            "par_magasin": [],
            "par_categorie": [],
        }

    df["sale_date"] = pd.to_datetime(df["sale_date"])
    df["mois"] = df["sale_date"].dt.to_period("M").astype(str)

    total_qty = int(df["quantity"].sum())
    total_rev = float(df["revenue"].sum())
    kpis = {
        "total_lignes": int(len(df)),
        "total_quantite": total_qty,
        "total_ca_mad": round(total_rev, 2),
        "prix_moyen_pondere_mad": round(total_rev / total_qty, 2) if total_qty > 0 else 0.0,
        "nb_produits": int(df["product_code"].nunique()),
        "nb_magasins": int(df["store_name"].nunique()),
        "date_min": df["sale_date"].min().strftime("%Y-%m-%d"),
        "date_max": df["sale_date"].max().strftime("%Y-%m-%d"),
    }

    by_month = (
        df.groupby("mois", as_index=False)[["quantity", "revenue"]]
        .sum()
        .sort_values("mois")
    )
    by_prod = (
        df.groupby(["product_code", "product_name", "category"], as_index=False)[["quantity", "revenue"]]
        .sum()
        .sort_values("revenue", ascending=False)
    )
    by_store = (
        df.groupby("store_name", as_index=False)[["quantity", "revenue"]]
        .sum()
        .sort_values("revenue", ascending=False)
    )
    by_cat = (
        df.groupby("category", as_index=False)[["quantity", "revenue"]]
        .sum()
        .sort_values("revenue", ascending=False)
    )

    return {
        "kpis": kpis,
        "par_mois": [
            {"mois": r["mois"], "quantite": int(r["quantity"]), "ca_mad": round(float(r["revenue"]), 2)}
            for _, r in by_month.iterrows()
        ],
        "par_produit": [
            {
                "code": r["product_code"],
                "nom": r["product_name"],
                "categorie": r["category"],
                "quantite": int(r["quantity"]),
                "ca_mad": round(float(r["revenue"]), 2),
            }
            for _, r in by_prod.iterrows()
        ],
        "par_magasin": [
            {"magasin": r["store_name"], "quantite": int(r["quantity"]), "ca_mad": round(float(r["revenue"]), 2)}
            for _, r in by_store.iterrows()
        ],
        "par_categorie": [
            {"categorie": r["category"], "quantite": int(r["quantity"]), "ca_mad": round(float(r["revenue"]), 2)}
            for _, r in by_cat.iterrows()
        ],
    }


def forecast_points_to_csv(forecast_dict: dict[str, Any]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "date",
            "produit",
            "magasin",
            "scenario",
            "modele",
            "quantite_prevue",
            "chiffre_affaires_prevu_mad",
            "lower_80",
            "upper_80",
            "lower_95",
            "upper_95",
        ]
    )
    for pt in forecast_dict["points"]:
        writer.writerow(
            [
                pt["date"],
                forecast_dict["product_code"],
                forecast_dict["store_name"],
                forecast_dict["scenario"],
                forecast_dict["model_name"],
                pt["quantite_prevue"],
                pt["chiffre_affaires_prevu"],
                pt["lower_80"],
                pt["upper_80"],
                pt["lower_95"],
                pt["upper_95"],
            ]
        )
    return buf.getvalue()
