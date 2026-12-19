"""Sales reporting and stockout risk alert endpoints."""

from datetime import date

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from backend.app.database import get_db_from_app
from backend.app.responses import err, ok
from backend.app.security import AuthPrincipal, require_roles
from backend.app.services.forecasting import ForecastingError, compute_stockout_alerts
from backend.app.services.reporting import build_sales_report
from backend.schemas.forecast import StockAlertRequest

router = APIRouter(prefix="/api/v1", tags=["Rapports & Alertes"])


@router.get("/rapports/ventes", summary="Obtenir les agregats commerciaux")
def rapport_ventes(
    date_debut: date | None = Query(default=None),
    date_fin: date | None = Query(default=None),
    magasin: str | None = Query(default=None),
    categorie: str | None = Query(default=None),
    _principal: AuthPrincipal = Depends(require_roles("admin", "commercial", "stock")),
    db: Session = Depends(get_db_from_app),
):
    if date_debut and date_fin and date_debut > date_fin:
        return err("INVALID_PERIOD", "date_debut doit preceder date_fin.", 422)
    report = build_sales_report(
        db,
        date_from=date_debut,
        date_to=date_fin,
        store_name=magasin,
        category=categorie,
    )
    return ok(data=report, message="Rapport de ventes genere")


@router.post("/alertes/rupture", summary="Calculer les alertes de risque de rupture de stock (extension)")
def alertes_rupture(
    request: Request,
    payload: StockAlertRequest,
    _principal: AuthPrincipal = Depends(require_roles("admin", "stock", "commercial")),
    db: Session = Depends(get_db_from_app),
):
    settings = request.app.state.settings
    try:
        data = compute_stockout_alerts(
            db,
            settings.artifacts_path,
            horizon_days=payload.horizon_days,
            safety_factor=payload.safety_factor,
            store_name=payload.store_name,
        )
    except ForecastingError as exc:
        return err(exc.code, exc.message, exc.status_code, exc.details)
    return ok(data=data, message="Analyse des risques de rupture terminee")
