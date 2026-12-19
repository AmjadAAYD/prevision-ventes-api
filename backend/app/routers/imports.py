"""CSV sales and stock import endpoints."""

import json

from fastapi import APIRouter, Depends, File, Request, UploadFile
from sqlalchemy.orm import Session

from backend.app.database import get_db_from_app
from backend.app.limiter import limiter
from backend.app.responses import err, ok
from backend.app.security import AuthPrincipal, require_roles
from backend.app.services.ingestion import IngestionValidationError, import_sales_csv, import_stocks_csv
from backend.repositories.sales_repo import list_recent_imports

router = APIRouter(prefix="/api/v1/donnees", tags=["Import de donnees"])


@router.post("/importer", summary="Importer et valider un fichier CSV de ventes")
@limiter.limit("10/minute")
async def importer_ventes(
    request: Request,
    file: UploadFile = File(...),
    principal: AuthPrincipal = Depends(require_roles("admin", "commercial")),
    db: Session = Depends(get_db_from_app),
):
    settings = request.app.state.settings
    content = await file.read()
    try:
        result = import_sales_csv(
            db,
            filename=file.filename or "upload.csv",
            content=content,
            uploaded_by=principal.username,
            max_upload_mb=settings.max_upload_mb,
            max_rows=settings.max_upload_rows,
        )
    except IngestionValidationError as exc:
        return err(exc.code, exc.message, exc.status_code, exc.details)

    if result["rows_inserted"] == 0 and result["rows_rejected"] > 0:
        return err(
            "ALL_ROWS_REJECTED",
            "Toutes les lignes du fichier sont invalides.",
            422,
            result["errors_sample"],
        )

    status_code = 201 if result["rows_inserted"] > 0 else 200
    msg = (
        f"Import termine : {result['rows_inserted']} inseree(s), "
        f"{result['rows_duplicates']} doublon(s), {result['rows_rejected']} rejetee(s)."
    )
    return ok(data=result, message=msg, status_code=status_code)


@router.post("/stocks/importer", summary="Importer un instantane CSV de stocks fictifs")
@limiter.limit("10/minute")
async def importer_stocks(
    request: Request,
    file: UploadFile = File(...),
    _principal: AuthPrincipal = Depends(require_roles("admin", "stock")),
    db: Session = Depends(get_db_from_app),
):
    if not (file.filename or "").lower().endswith(".csv"):
        return err("INVALID_FILE_TYPE", "Seuls les fichiers .csv sont autorises.", 400)
    content = await file.read()
    if len(content) == 0:
        return err("EMPTY_FILE", "Fichier stocks vide.", 422)
    result = import_stocks_csv(db, content=content)
    return ok(data=result, message="Instantane de stock importe")


@router.get("/imports", summary="Consulter l'historique des imports CSV")
def historique_imports(
    _principal: AuthPrincipal = Depends(require_roles("admin", "commercial", "stock")),
    db: Session = Depends(get_db_from_app),
):
    batches = list_recent_imports(db, limit=25)
    return ok(
        data=[
            {
                "id": b.id,
                "filename": b.filename,
                "uploaded_by": b.uploaded_by,
                "rows_total": b.rows_total,
                "rows_inserted": b.rows_inserted,
                "rows_duplicates": b.rows_duplicates,
                "rows_rejected": b.rows_rejected,
                "status": b.status,
                "errors_sample": json.loads(b.errors_json),
                "created_at": b.created_at.isoformat(),
            }
            for b in batches
        ],
        message="Historique des imports",
    )
