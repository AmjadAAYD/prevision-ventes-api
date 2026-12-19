"""Health and service metadata endpoints."""

from fastapi import APIRouter, Depends, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.database import get_db_from_app
from backend.app.models import Sale
from backend.app.responses import ok
from backend.repositories.sales_repo import get_selected_model_run

router = APIRouter(prefix="/api/v1", tags=["Sante"])


@router.get("/health", summary="Verifier l'etat de l'API, de la base et du modele")
def health_check(request: Request, db: Session = Depends(get_db_from_app)):
    settings = request.app.state.settings
    sales_count = db.execute(select(func.count(Sale.id))).scalar() or 0
    selected = get_selected_model_run(db)
    return ok(
        data={
            "service": settings.app_name,
            "version": "1.0.0",
            "status": "ok",
            "database": "connected",
            "sales_rows": int(sales_count),
            "model_ready": selected is not None,
            "active_model": selected.model_name if selected else None,
        },
        message="Service operationnel",
    )
