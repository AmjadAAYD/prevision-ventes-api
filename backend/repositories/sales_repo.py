"""Repository helpers for sales, products, stores, forecasts, and models."""
from __future__ import annotations

from datetime import date
from typing import Any

import pandas as pd
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from backend.app.models import (
    AuditLog,
    Forecast,
    ImportBatch,
    ModelRun,
    Product,
    Sale,
    StockLevel,
    Store,
)


def list_products(db: Session, category: str | None = None, store_name: str | None = None) -> list[dict[str, Any]]:
    stmt = (
        select(
            Product.code,
            Product.name,
            Product.category,
            func.count(Sale.id).label("nb_lignes"),
            func.coalesce(func.sum(Sale.quantity), 0).label("total_quantite"),
            func.coalesce(func.sum(Sale.revenue), 0.0).label("total_ca"),
            func.min(Sale.sale_date).label("date_min"),
            func.max(Sale.sale_date).label("date_max"),
        )
        .outerjoin(Sale, Sale.product_id == Product.id)
        .outerjoin(Store, Store.id == Sale.store_id)
        .group_by(Product.id)
        .order_by(Product.code)
    )
    if category:
        stmt = stmt.where(Product.category == category)
    if store_name:
        stmt = stmt.where(Store.name == store_name)

    rows = db.execute(stmt).all()
    return [
        {
            "code": r.code,
            "nom": r.name,
            "categorie": r.category,
            "nb_lignes": int(r.nb_lignes),
            "total_quantite": int(r.total_quantite),
            "total_ca_mad": round(float(r.total_ca), 2),
            "date_min": r.date_min.isoformat() if r.date_min else None,
            "date_max": r.date_max.isoformat() if r.date_max else None,
        }
        for r in rows
    ]


def list_stores(db: Session) -> list[dict[str, Any]]:
    stmt = (
        select(
            Store.name,
            func.count(Sale.id).label("nb_lignes"),
            func.coalesce(func.sum(Sale.quantity), 0).label("total_quantite"),
            func.coalesce(func.sum(Sale.revenue), 0.0).label("total_ca"),
        )
        .outerjoin(Sale, Sale.store_id == Store.id)
        .group_by(Store.id)
        .order_by(Store.name)
    )
    return [
        {
            "nom": r.name,
            "nb_lignes": int(r.nb_lignes),
            "total_quantite": int(r.total_quantite),
            "total_ca_mad": round(float(r.total_ca), 2),
        }
        for r in db.execute(stmt).all()
    ]


def load_sales_dataframe(
    db: Session,
    *,
    product_code: str | None = None,
    store_name: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> pd.DataFrame:
    stmt = (
        select(
            Sale.sale_date,
            Product.code.label("product_code"),
            Product.name.label("product_name"),
            Product.category.label("category"),
            Store.name.label("store_name"),
            Sale.quantity,
            Sale.unit_price,
            Sale.revenue,
            Sale.promotion,
        )
        .join(Product, Sale.product_id == Product.id)
        .join(Store, Sale.store_id == Store.id)
        .order_by(Sale.sale_date, Store.name, Product.code)
    )
    if product_code:
        stmt = stmt.where(Product.code == product_code)
    if store_name:
        stmt = stmt.where(Store.name == store_name)
    if date_from:
        stmt = stmt.where(Sale.sale_date >= date_from)
    if date_to:
        stmt = stmt.where(Sale.sale_date <= date_to)

    rows = db.execute(stmt).all()
    if not rows:
        return pd.DataFrame(
            columns=[
                "sale_date",
                "product_code",
                "product_name",
                "category",
                "store_name",
                "quantity",
                "unit_price",
                "revenue",
                "promotion",
            ]
        )
    return pd.DataFrame(
        [
            {
                "sale_date": r.sale_date,
                "product_code": r.product_code,
                "product_name": r.product_name,
                "category": r.category,
                "store_name": r.store_name,
                "quantity": int(r.quantity),
                "unit_price": float(r.unit_price),
                "revenue": float(r.revenue),
                "promotion": int(r.promotion),
            }
            for r in rows
        ]
    )


def list_stocks(db: Session, store_name: str | None = None) -> list[dict[str, Any]]:
    stmt = (
        select(
            Product.code.label("product_code"),
            Product.name.label("product_name"),
            Product.category.label("category"),
            Store.name.label("store_name"),
            StockLevel.current_stock,
            StockLevel.lead_time_days,
        )
        .join(Product, StockLevel.product_id == Product.id)
        .join(Store, StockLevel.store_id == Store.id)
        .order_by(Store.name, Product.code)
    )
    if store_name:
        stmt = stmt.where(Store.name == store_name)
    return [
        {
            "product_code": r.product_code,
            "product_name": r.product_name,
            "category": r.category,
            "store_name": r.store_name,
            "current_stock": int(r.current_stock),
            "lead_time_days": int(r.lead_time_days),
        }
        for r in db.execute(stmt).all()
    ]


def list_model_runs(db: Session) -> list[ModelRun]:
    return list(db.execute(select(ModelRun).order_by(desc(ModelRun.created_at), ModelRun.rmse)).scalars().all())


def get_selected_model_run(db: Session) -> ModelRun | None:
    return db.execute(
        select(ModelRun).where(ModelRun.is_selected.is_(True)).order_by(desc(ModelRun.created_at))
    ).scalars().first()


def list_recent_imports(db: Session, limit: int = 20) -> list[ImportBatch]:
    return list(db.execute(select(ImportBatch).order_by(desc(ImportBatch.created_at)).limit(limit)).scalars().all())


def list_forecasts(db: Session, limit: int = 30) -> list[Forecast]:
    return list(db.execute(select(Forecast).order_by(desc(Forecast.created_at)).limit(limit)).scalars().all())


def get_forecast_by_id(db: Session, forecast_id: str) -> Forecast | None:
    return db.execute(select(Forecast).where(Forecast.id == forecast_id)).scalar_one_or_none()


def list_audit_logs(db: Session, limit: int = 100) -> list[AuditLog]:
    return list(db.execute(select(AuditLog).order_by(desc(AuditLog.timestamp)).limit(limit)).scalars().all())
