"""Sales forecasting, scenario comparison, and CSV export endpoints."""

import json

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from sqlalchemy.orm import Session

from backend.app.database import get_db_from_app
from backend.app.limiter import limiter
from backend.app.responses import err, ok
from backend.app.security import AuthPrincipal, require_roles
from backend.app.services.forecasting import (
    ForecastingError,
    compare_scenarios,
    create_and_store_forecast,
)
from backend.app.services.reporting import forecast_points_to_csv
from backend.repositories.sales_repo import get_forecast_by_id, list_forecasts
from backend.schemas.forecast import ForecastRequest, ScenarioCompareRequest

router = APIRouter(prefix="/api/v1/previsions", tags=["Previsions"])


@router.post("", summary="Calculer et enregistrer une prevision de ventes")
@limiter.limit("30/minute")
def creer_prevision(
    request: Request,
    payload: ForecastRequest,
    principal: AuthPrincipal = Depends(require_roles("admin", "commercial", "stock")),
    db: Session = Depends(get_db_from_app),
):
    settings = request.app.state.settings
    if payload.horizon_days > settings.max_forecast_horizon:
        return err(
            "INVALID_HORIZON",
            f"Horizon interdit ({payload.horizon_days} > {settings.max_forecast_horizon} jours).",
            422,
        )
    try:
        result = create_and_store_forecast(
            db,
            settings.artifacts_path,
            product_code=payload.product_code,
            store_name=payload.store_name,
            horizon_days=payload.horizon_days,
            scenario=payload.scenario,
            promo_multiplier=payload.promo_multiplier,
            planned_promo=payload.planned_promo,
            created_by=principal.username,
            min_history_days=settings.min_history_days,
        )
    except ForecastingError as exc:
        return err(exc.code, exc.message, exc.status_code, exc.details)

    return ok(data=result, message="Prevision calculee et enregistree", status_code=201)


@router.post("/scenarios", summary="Comparer les scenarios conservateur, central et optimiste")
@limiter.limit("30/minute")
def comparer_scenarios(
    request: Request,
    payload: ScenarioCompareRequest,
    _principal: AuthPrincipal = Depends(require_roles("admin", "commercial", "stock")),
    db: Session = Depends(get_db_from_app),
):
    settings = request.app.state.settings
    for h in payload.horizons:
        if h < 1 or h > settings.max_forecast_horizon:
            return err(
                "INVALID_HORIZON",
                f"Horizon hors limites (1-{settings.max_forecast_horizon} jours): {h}.",
                422,
            )
    try:
        result = compare_scenarios(
            db,
            settings.artifacts_path,
            product_code=payload.product_code,
            store_name=payload.store_name,
            horizons=payload.horizons,
            planned_promo=payload.planned_promo,
            min_history_days=settings.min_history_days,
        )
    except ForecastingError as exc:
        return err(exc.code, exc.message, exc.status_code, exc.details)
    return ok(data=result, message="Comparaison des scenarios calculee")


@router.get("", summary="Lister les previsions enregistrees")
def lister_previsions(
    limit: int = Query(default=20, ge=1, le=100),
    _principal: AuthPrincipal = Depends(require_roles("admin", "commercial", "stock")),
    db: Session = Depends(get_db_from_app),
):
    rows = list_forecasts(db, limit=limit)
    return ok(
        data=[
            {
                "id": r.id,
                "product_code": r.product_code,
                "store_name": r.store_name,
                "model_name": r.model_name,
                "horizon_days": r.horizon_days,
                "scenario": r.scenario,
                "predicted_total_qty": r.predicted_total_qty,
                "predicted_total_revenue_mad": r.predicted_total_revenue,
                "created_by": r.created_by,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ],
        message=f"{len(rows)} prevision(s) recuperee(s)",
    )


@router.get("/{forecast_id}", summary="Consulter le detail d'une prevision enregistree")
def detail_prevision(
    forecast_id: str,
    _principal: AuthPrincipal = Depends(require_roles("admin", "commercial", "stock")),
    db: Session = Depends(get_db_from_app),
):
    record = get_forecast_by_id(db, forecast_id)
    if record is None:
        return err("NOT_FOUND", "Prevision introuvable.", 404)
    return ok(
        data={
            "id": record.id,
            "product_code": record.product_code,
            "store_name": record.store_name,
            "model_name": record.model_name,
            "horizon_days": record.horizon_days,
            "scenario": record.scenario,
            "promo_multiplier": record.promo_multiplier,
            "history_days": record.history_days,
            "predicted_total_qty": record.predicted_total_qty,
            "predicted_total_revenue_mad": record.predicted_total_revenue,
            "points": json.loads(record.points_json),
            "warnings": json.loads(record.warnings_json),
            "created_by": record.created_by,
            "created_at": record.created_at.isoformat(),
        },
        message="Detail de la prevision",
    )


@router.get("/{forecast_id}/export", summary="Exporter une prevision au format CSV")
def exporter_prevision_csv(
    forecast_id: str,
    _principal: AuthPrincipal = Depends(require_roles("admin", "commercial", "stock")),
    db: Session = Depends(get_db_from_app),
):
    record = get_forecast_by_id(db, forecast_id)
    if record is None:
        return err("NOT_FOUND", "Prevision introuvable.", 404)

    csv_text = forecast_points_to_csv(
        {
            "product_code": record.product_code,
            "store_name": record.store_name,
            "scenario": record.scenario,
            "model_name": record.model_name,
            "points": json.loads(record.points_json),
        }
    )
    filename = f"prevision_{record.product_code}_{record.store_name}_{record.horizon_days}j.csv"
    return Response(
        content=csv_text,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
