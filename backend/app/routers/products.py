"""Catalog endpoints for products and stores."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.app.database import get_db_from_app
from backend.app.responses import ok
from backend.app.security import AuthPrincipal, require_roles
from backend.repositories.sales_repo import list_products, list_stores

router = APIRouter(prefix="/api/v1", tags=["Catalogue"])


@router.get("/produits", summary="Lister les produits disponibles")
def get_produits(
    categorie: str | None = Query(default=None),
    magasin: str | None = Query(default=None),
    _principal: AuthPrincipal = Depends(require_roles("admin", "commercial", "stock")),
    db: Session = Depends(get_db_from_app),
):
    data = list_products(db, category=categorie, store_name=magasin)
    return ok(data=data, message=f"{len(data)} produit(s) trouve(s)")


@router.get("/magasins", summary="Lister les magasins disponibles")
def get_magasins(
    _principal: AuthPrincipal = Depends(require_roles("admin", "commercial", "stock")),
    db: Session = Depends(get_db_from_app),
):
    data = list_stores(db)
    return ok(data=data, message=f"{len(data)} magasin(s) trouve(s)")
