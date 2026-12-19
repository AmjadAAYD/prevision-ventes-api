"""Model evaluation and retraining endpoints."""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from backend.app.database import get_db_from_app
from backend.app.limiter import limiter
from backend.app.responses import err, ok
from backend.app.security import AuthPrincipal, require_roles
from backend.app.services.forecasting import (
    ForecastingError,
    get_evaluation_report,
    train_and_persist_models,
)

router = APIRouter(prefix="/api/v1/modeles", tags=["Modeles IA"])


@router.get("/evaluation", summary="Retourner les metriques d'evaluation des modeles")
def evaluation_modeles(
    request: Request,
    _principal: AuthPrincipal = Depends(require_roles("admin", "commercial", "stock")),
    db: Session = Depends(get_db_from_app),
):
    settings = request.app.state.settings
    try:
        report = get_evaluation_report(db, settings.artifacts_path)
    except ForecastingError as exc:
        return err(exc.code, exc.message, exc.status_code, exc.details)
    return ok(data=report, message="Metriques d'evaluation chargees")


@router.post("/entrainer", summary="Reentrainer et comparer les modeles (admin uniquement)")
@limiter.limit("6/minute")
def entrainer_modeles(
    request: Request,
    _principal: AuthPrincipal = Depends(require_roles("admin")),
    db: Session = Depends(get_db_from_app),
):
    settings = request.app.state.settings
    try:
        report = train_and_persist_models(
            db,
            settings.artifacts_path,
            test_horizon_days=settings.test_horizon_days,
        )
    except ForecastingError as exc:
        return err(exc.code, exc.message, exc.status_code, exc.details)
    return ok(
        data=report,
        message=f"Entrainement termine. Meilleur modele : {report['best_model_label']}",
    )
