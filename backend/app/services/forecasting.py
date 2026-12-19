"""Forecasting orchestration, artifact persistence, scenarios, and stockout alerts."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from uuid import uuid4

import joblib
from sqlalchemy import delete
from sqlalchemy.orm import Session

from backend.ai.evaluator import SCENARIO_MULTIPLIERS, evaluate_and_train, forecast_series
from backend.ai.models import MODEL_LABELS
from backend.app.models import Forecast, ModelRun
from backend.repositories.sales_repo import (
    get_selected_model_run,
    list_model_runs,
    list_stocks,
    load_sales_dataframe,
)


class ForecastingError(Exception):
    def __init__(self, code: str, message: str, status_code: int = 422, details: list[Any] | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or []


def train_and_persist_models(
    db: Session,
    artifacts_dir: Path,
    *,
    test_horizon_days: int = 90,
) -> dict[str, Any]:
    df = load_sales_dataframe(db)
    if df.empty:
        raise ForecastingError(
            "NO_SALES_DATA",
            "Aucune donnee de ventes disponible pour entrainer les modeles.",
            status_code=422,
        )

    try:
        bundle = evaluate_and_train(df, test_horizon_days=test_horizon_days)
    except ValueError as exc:
        raise ForecastingError("INSUFFICIENT_DATA", str(exc), status_code=422) from exc

    artifacts_dir.mkdir(parents=True, exist_ok=True)
    # Persist full model + metadata for winning architecture and evaluation JSON
    artifact_file = artifacts_dir / f"model_{bundle.best_model_name}.joblib"
    payload = {
        "model_name": bundle.best_model_name,
        "origin_date_iso": bundle.origin_date_iso,
        "model": bundle.best_full_model,
        "quantiles": bundle.best_quantiles,
        "split_info": bundle.split_info,
    }
    joblib.dump(payload, artifact_file)

    # Replace previous model runs cleanly so evaluation reflects current dataset
    db.execute(delete(ModelRun))
    for item in bundle.results:
        m = item["metrics"]
        run = ModelRun(
            model_name=item["model_name"],
            is_selected=(item["model_name"] == bundle.best_model_name),
            train_start=bundle.split_info["train_start"],
            train_end=bundle.split_info["train_end"],
            test_start=bundle.split_info["test_start"],
            test_end=bundle.split_info["test_end"],
            train_rows=bundle.split_info["train_rows"],
            test_rows=bundle.split_info["test_rows"],
            mae=m["mae"],
            rmse=m["rmse"],
            wape=m["wape"],
            r2=m["r2"],
            per_product_json=json.dumps(item["per_product"], ensure_ascii=False),
            residual_quantiles_json=json.dumps(item["residual_quantiles"], ensure_ascii=False),
            artifact_path=str(artifact_file.name) if item["model_name"] == bundle.best_model_name else "",
        )
        db.add(run)
    db.commit()

    eval_summary = {
        "best_model": bundle.best_model_name,
        "best_model_label": MODEL_LABELS.get(bundle.best_model_name, bundle.best_model_name),
        "split": bundle.split_info,
        "models": bundle.results,
        "method_notes": (
            "Decoupage strictement chronologique sans fuite de donnees (lags et moyennes mobiles "
            "decales de 1 jour). Les intervalles 80% et 95% sont calcules empiriquement sur les "
            "residus de test et restent indicatifs."
        ),
    }
    (artifacts_dir / "latest_evaluation.json").write_text(
        json.dumps(eval_summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return eval_summary


def load_active_artifact(db: Session, artifacts_dir: Path) -> dict[str, Any]:
    selected = get_selected_model_run(db)
    if selected is None:
        raise ForecastingError(
            "MODEL_NOT_TRAINED",
            "Aucun modele entraine. Importez des ventes et lancez l'entrainement.",
            status_code=503,
        )
    path = artifacts_dir / selected.artifact_path
    if not path.exists():
        # Rebuild automatically from current database if artifact file is missing
        train_and_persist_models(db, artifacts_dir)
        selected = get_selected_model_run(db)
        assert selected is not None
        path = artifacts_dir / selected.artifact_path
    return joblib.load(path)


def create_and_store_forecast(
    db: Session,
    artifacts_dir: Path,
    *,
    product_code: str,
    store_name: str,
    horizon_days: int,
    scenario: str,
    promo_multiplier: float,
    planned_promo: bool,
    created_by: str,
    min_history_days: int = 28,
) -> dict[str, Any]:
    series_df = load_sales_dataframe(db, product_code=product_code, store_name=store_name)
    if series_df.empty:
        raise ForecastingError(
            "PRODUCT_STORE_NOT_FOUND",
            f"Aucune vente trouvee pour le produit '{product_code}' dans '{store_name}'.",
            status_code=404,
        )

    history_days = int(series_df["sale_date"].nunique())
    if history_days < min_history_days:
        raise ForecastingError(
            "INSUFFICIENT_DATA",
            f"Historique insuffisant ({history_days} jours disponibles, minimum {min_history_days} requis).",
            status_code=422,
            details=[{"history_days": history_days, "min_required": min_history_days}],
        )

    artifact = load_active_artifact(db, artifacts_dir)
    points = forecast_series(
        model=artifact["model"],
        origin_date_iso=artifact["origin_date_iso"],
        product_code=product_code,
        store_name=store_name,
        series_df=series_df,
        horizon_days=horizon_days,
        quantiles=artifact["quantiles"],
        scenario=scenario,
        promo_multiplier=promo_multiplier,
        planned_promo=planned_promo,
    )

    warnings: list[str] = [
        "Prevision indicative basee sur les tendances historiques. Les intervalles 80% et 95% ne constituent pas une garantie."
    ]
    if history_days < 90:
        warnings.append("Historique court (< 90 jours) : saisonnalite annuelle non captee.")
    if horizon_days > 30:
        warnings.append("Horizon long (> 30 jours) : l'erreur cumulee augmente avec le pas de prevision.")
    if planned_promo:
        warnings.append("Simulation avec promotion active (-10% prix moyen, effet hausse estime par le modele).")

    total_qty = round(sum(p["quantite_prevue"] for p in points), 2)
    total_rev = round(sum(p["chiffre_affaires_prevu"] for p in points), 2)

    # Keep recent 60 days of history alongside forecast points for plotting
    recent_hist = (
        series_df.sort_values("sale_date")
        .tail(60)
        .apply(
            lambda r: {
                "date": r["sale_date"].isoformat(),
                "quantite": int(r["quantity"]),
                "chiffre_affaires": round(float(r["revenue"]), 2),
                "promotion": int(r["promotion"]),
            },
            axis=1,
        )
        .tolist()
    )

    forecast_id = str(uuid4())
    record = Forecast(
        id=forecast_id,
        product_code=product_code,
        store_name=store_name,
        model_name=artifact["model_name"],
        horizon_days=horizon_days,
        scenario=scenario,
        promo_multiplier=promo_multiplier,
        history_days=history_days,
        predicted_total_qty=total_qty,
        predicted_total_revenue=total_rev,
        points_json=json.dumps(points, ensure_ascii=False),
        warnings_json=json.dumps(warnings, ensure_ascii=False),
        created_by=created_by,
    )
    db.add(record)
    db.commit()

    return {
        "id": forecast_id,
        "product_code": product_code,
        "store_name": store_name,
        "model_name": artifact["model_name"],
        "model_label": MODEL_LABELS.get(artifact["model_name"], artifact["model_name"]),
        "horizon_days": horizon_days,
        "scenario": scenario,
        "promo_multiplier": promo_multiplier,
        "planned_promo": planned_promo,
        "history_days": history_days,
        "predicted_total_qty": total_qty,
        "predicted_total_revenue_mad": total_rev,
        "avg_daily_qty": round(total_qty / max(horizon_days, 1), 2),
        "points": points,
        "recent_history": recent_hist,
        "warnings": warnings,
        "created_at": record.created_at.isoformat(),
    }


def compare_scenarios(
    db: Session,
    artifacts_dir: Path,
    *,
    product_code: str,
    store_name: str,
    horizons: list[int],
    planned_promo: bool,
    min_history_days: int = 28,
) -> dict[str, Any]:
    series_df = load_sales_dataframe(db, product_code=product_code, store_name=store_name)
    if series_df.empty:
        raise ForecastingError("PRODUCT_STORE_NOT_FOUND", "Couple produit/magasin introuvable.", status_code=404)
    history_days = int(series_df["sale_date"].nunique())
    if history_days < min_history_days:
        raise ForecastingError("INSUFFICIENT_DATA", "Historique insuffisant pour comparer les scenarios.", status_code=422)

    artifact = load_active_artifact(db, artifacts_dir)
    max_h = max(horizons)
    by_scenario: dict[str, list[dict[str, Any]]] = {}
    for scen in SCENARIO_MULTIPLIERS:
        pts = forecast_series(
            model=artifact["model"],
            origin_date_iso=artifact["origin_date_iso"],
            product_code=product_code,
            store_name=store_name,
            series_df=series_df,
            horizon_days=max_h,
            quantiles=artifact["quantiles"],
            scenario=scen,
            promo_multiplier=1.0,
            planned_promo=planned_promo,
        )
        by_scenario[scen] = pts

    table = []
    for h in sorted(set(horizons)):
        row: dict[str, Any] = {"horizon_jours": h}
        for scen in SCENARIO_MULTIPLIERS:
            subset = by_scenario[scen][:h]
            row[f"{scen}_quantite"] = round(sum(p["quantite_prevue"] for p in subset), 2)
            row[f"{scen}_ca_mad"] = round(sum(p["chiffre_affaires_prevu"] for p in subset), 2)
        table.append(row)

    return {
        "product_code": product_code,
        "store_name": store_name,
        "model_name": artifact["model_name"],
        "planned_promo": planned_promo,
        "comparaison": table,
        "series": by_scenario,
    }


def compute_stockout_alerts(
    db: Session,
    artifacts_dir: Path,
    *,
    horizon_days: int = 30,
    safety_factor: float = 1.20,
    store_name: str | None = None,
) -> dict[str, Any]:
    """Optional extension: combine forecast demand with current stock snapshot to flag stockout risk."""
    stocks = list_stocks(db, store_name=store_name)
    if not stocks:
        return {"alerts": [], "summary": {"critique": 0, "attention": 0, "ok": 0}}

    artifact = load_active_artifact(db, artifacts_dir)
    sales_df = load_sales_dataframe(db, store_name=store_name)
    alerts = []
    counts = {"critique": 0, "attention": 0, "ok": 0}

    for st in stocks:
        sub = sales_df[
            (sales_df["product_code"] == st["product_code"])
            & (sales_df["store_name"] == st["store_name"])
        ]
        if len(sub) < 28:
            continue
        pts = forecast_series(
            model=artifact["model"],
            origin_date_iso=artifact["origin_date_iso"],
            product_code=st["product_code"],
            store_name=st["store_name"],
            series_df=sub,
            horizon_days=horizon_days,
            quantiles=artifact["quantiles"],
            scenario="central",
        )
        demand_horizon = sum(p["quantite_prevue"] for p in pts)
        avg_daily = max(0.01, demand_horizon / horizon_days)
        days_coverage = st["current_stock"] / avg_daily
        target_stock = demand_horizon * safety_factor
        recommended_order = max(0, int(round(target_stock - st["current_stock"])))

        # Estimate stockout date if stock < forecast sum
        cumulative = 0.0
        rupture_date = None
        for p in pts:
            cumulative += p["quantite_prevue"]
            if cumulative > st["current_stock"]:
                rupture_date = p["date"]
                break

        lead = st["lead_time_days"]
        if days_coverage <= lead + 2:
            level = "critique"
        elif days_coverage <= lead + 10:
            level = "attention"
        else:
            level = "ok"
        counts[level] += 1

        alerts.append(
            {
                "product_code": st["product_code"],
                "product_name": st["product_name"],
                "category": st["category"],
                "store_name": st["store_name"],
                "stock_actuel": st["current_stock"],
                "delai_reappro_jours": lead,
                "demande_prevue_horizon": round(demand_horizon, 1),
                "demande_moy_jour": round(avg_daily, 1),
                "couverture_jours": round(days_coverage, 1),
                "date_rupture_estimee": rupture_date,
                "commande_recommandee": recommended_order,
                "niveau_risque": level,
            }
        )

    severity_rank = {"critique": 0, "attention": 1, "ok": 2}
    alerts.sort(key=lambda a: (severity_rank[a["niveau_risque"]], a["couverture_jours"]))
    return {
        "horizon_jours": horizon_days,
        "facteur_securite": safety_factor,
        "modele_utilise": artifact["model_name"],
        "summary": counts,
        "alerts": alerts,
    }


def get_evaluation_report(db: Session, artifacts_dir: Path) -> dict[str, Any]:
    eval_file = artifacts_dir / "latest_evaluation.json"
    if eval_file.exists():
        return json.loads(eval_file.read_text(encoding="utf-8"))

    runs = list_model_runs(db)
    if not runs:
        raise ForecastingError(
            "NO_EVALUATION",
            "Aucune evaluation disponible. Lancez d'abord l'entrainement des modeles.",
            status_code=404,
        )
    first = runs[0]
    models = [
        {
            "model_name": r.model_name,
            "label": MODEL_LABELS.get(r.model_name, r.model_name),
            "is_baseline": r.model_name in ("naive_s7", "moving_avg_7"),
            "is_selected": r.is_selected,
            "metrics": {"mae": r.mae, "rmse": r.rmse, "wape": r.wape, "r2": r.r2},
            "per_product": json.loads(r.per_product_json),
            "residual_quantiles": json.loads(r.residual_quantiles_json),
        }
        for r in runs
    ]
    selected = next((m["model_name"] for m in models if m["is_selected"]), models[0]["model_name"])
    return {
        "best_model": selected,
        "best_model_label": MODEL_LABELS.get(selected, selected),
        "split": {
            "train_start": first.train_start,
            "train_end": first.train_end,
            "test_start": first.test_start,
            "test_end": first.test_end,
            "train_rows": first.train_rows,
            "test_rows": first.test_rows,
        },
        "models": models,
    }
