"""Strict CSV ingestion, validation, deduplication, and persistence."""
from __future__ import annotations

import csv
import io
import json
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models import ImportBatch, Product, Sale, StockLevel, Store

REQUIRED_COLUMNS = {"date", "produit", "quantite", "prix"}
MAX_REPORTED_ERRORS = 50


class IngestionValidationError(Exception):
    """Raised when uploaded file cannot be accepted at all."""
    def __init__(self, code: str, message: str, status_code: int = 400, details: list[Any] | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or []


def _parse_date(raw: str) -> datetime.date:
    value = raw.strip()
    if not value:
        raise ValueError("date vide")
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"format de date invalide ('{value}')")


def _decode_csv_bytes(content: bytes) -> str:
    for enc in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            return content.decode(enc)
        except UnicodeDecodeError:
            continue
    raise IngestionValidationError(
        "INVALID_ENCODING",
        "Impossible de decoder le fichier CSV (UTF-8 attendu).",
        status_code=400,
    )


def _normalize_header(h: str) -> str:
    return (
        h.strip()
        .lower()
        .replace("é", "e")
        .replace("è", "e")
        .replace("ê", "e")
        .replace(" ", "_")
    )


def import_sales_csv(
    db: Session,
    *,
    filename: str,
    content: bytes,
    uploaded_by: str,
    max_upload_mb: int = 5,
    max_rows: int = 50000,
) -> dict[str, Any]:
    safe_name = (filename or "upload.csv").replace("\\", "/").split("/")[-1][:180]
    if not safe_name.lower().endswith(".csv"):
        raise IngestionValidationError(
            "INVALID_FILE_TYPE",
            "Seuls les fichiers avec extension .csv sont autorises.",
            status_code=400,
        )

    if len(content) == 0:
        raise IngestionValidationError(
            "EMPTY_FILE",
            "Le fichier CSV est vide.",
            status_code=422,
        )

    max_bytes = max_upload_mb * 1024 * 1024
    if len(content) > max_bytes:
        raise IngestionValidationError(
            "FILE_TOO_LARGE",
            f"Taille maximale depassee ({max_upload_mb} Mo).",
            status_code=413,
        )

    text = _decode_csv_bytes(content)
    # Detect delimiter safely (comma or semicolon)
    sample_line = text.splitlines()[0] if text.splitlines() else ""
    delimiter = ";" if sample_line.count(";") > sample_line.count(",") else ","

    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    if not reader.fieldnames:
        raise IngestionValidationError(
            "EMPTY_HEADER",
            "En-tete CSV manquant.",
            status_code=422,
        )

    header_map = {orig: _normalize_header(orig) for orig in reader.fieldnames}
    present = set(header_map.values())
    missing = sorted(REQUIRED_COLUMNS - present)
    if missing:
        raise IngestionValidationError(
            "MISSING_COLUMNS",
            f"Colonnes obligatoires manquantes : {', '.join(missing)}.",
            status_code=422,
            details=[{"missing_columns": missing, "found_columns": sorted(present)}],
        )

    raw_rows = list(reader)
    if len(raw_rows) == 0:
        raise IngestionValidationError("NO_DATA_ROWS", "Le fichier CSV ne contient aucune ligne de donnees.", status_code=422)
    if len(raw_rows) > max_rows:
        raise IngestionValidationError(
            "TOO_MANY_ROWS",
            f"Nombre de lignes depasse ({len(raw_rows)} > {max_rows}).",
            status_code=422,
        )

    # Preload existing products, stores, and sale keys to keep batch inserts fast
    products_by_code = {p.code: p for p in db.execute(select(Product)).scalars().all()}
    stores_by_name = {s.name: s for s in db.execute(select(Store)).scalars().all()}
    existing_keys = {
        (r.sale_date, r.product_id, r.store_id)
        for r in db.execute(select(Sale.sale_date, Sale.product_id, Sale.store_id)).all()
    }

    batch = ImportBatch(
        filename=safe_name,
        uploaded_by=uploaded_by,
        rows_total=len(raw_rows),
        status="processing",
    )
    db.add(batch)
    db.flush()

    errors: list[dict[str, Any]] = []
    seen_in_file: set[tuple[Any, str, str]] = set()
    to_insert: list[Sale] = []
    duplicates = 0
    rejected = 0

    for line_num, raw_row in enumerate(raw_rows, start=2):
        row = {header_map[k]: (v.strip() if isinstance(v, str) else "") for k, v in raw_row.items() if k is not None}
        row_errs: list[str] = []

        sale_dt = None
        try:
            sale_dt = _parse_date(row.get("date", ""))
        except ValueError as exc:
            row_errs.append(str(exc))

        product_code = row.get("produit", "").strip()
        if not product_code or len(product_code) < 2 or len(product_code) > 32:
            row_errs.append("code produit manquant ou longueur invalide (2-32 caracteres)")

        qty_val = None
        raw_qty = row.get("quantite", "")
        try:
            qty_float = float(raw_qty.replace(",", "."))
            if not qty_float.is_integer():
                row_errs.append(f"quantite non entiere ('{raw_qty}')")
            else:
                qty_val = int(qty_float)
                if qty_val < 0 or qty_val > 100000:
                    row_errs.append(f"quantite hors plage autorisee ({qty_val})")
        except ValueError:
            row_errs.append(f"quantite invalide ('{raw_qty}')")

        price_val = None
        raw_price = row.get("prix", "")
        try:
            price_val = float(raw_price.replace(",", "."))
            if price_val <= 0 or price_val > 1000000:
                row_errs.append(f"prix invalide ({price_val}, doit etre > 0)")
        except ValueError:
            row_errs.append(f"prix non numerique ('{raw_price}')")

        store_name = row.get("magasin", "").strip() or "Magasin-Principal"
        product_name = row.get("nom_produit", "").strip() or product_code
        category = row.get("categorie", "").strip() or "General"

        promo_val = 0
        raw_promo = row.get("promotion", "")
        if raw_promo != "":
            if raw_promo in ("0", "1"):
                promo_val = int(raw_promo)
            elif raw_promo.lower() in ("true", "oui"):
                promo_val = 1
            elif raw_promo.lower() in ("false", "non"):
                promo_val = 0
            else:
                row_errs.append(f"promotion invalide ('{raw_promo}', attendu 0 ou 1)")

        if row_errs:
            rejected += 1
            if len(errors) < MAX_REPORTED_ERRORS:
                errors.append({"ligne": line_num, "erreurs": row_errs})
            continue

        assert sale_dt is not None and qty_val is not None and price_val is not None
        file_key = (sale_dt, product_code, store_name)
        if file_key in seen_in_file:
            duplicates += 1
            continue
        seen_in_file.add(file_key)

        product = products_by_code.get(product_code)
        if product is None:
            product = Product(code=product_code, name=product_name, category=category)
            db.add(product)
            db.flush()
            products_by_code[product_code] = product

        store = stores_by_name.get(store_name)
        if store is None:
            store = Store(name=store_name)
            db.add(store)
            db.flush()
            stores_by_name[store_name] = store

        db_key = (sale_dt, product.id, store.id)
        if db_key in existing_keys:
            duplicates += 1
            continue
        existing_keys.add(db_key)

        to_insert.append(
            Sale(
                sale_date=sale_dt,
                product_id=product.id,
                store_id=store.id,
                quantity=qty_val,
                unit_price=round(price_val, 2),
                revenue=round(qty_val * price_val, 2),
                promotion=promo_val,
                batch_id=batch.id,
            )
        )

    if to_insert:
        db.add_all(to_insert)

    inserted = len(to_insert)
    if inserted == 0 and rejected > 0:
        batch.status = "rejected"
    elif rejected > 0 or duplicates > 0:
        batch.status = "partial"
    else:
        batch.status = "ok"

    batch.rows_inserted = inserted
    batch.rows_duplicates = duplicates
    batch.rows_rejected = rejected
    batch.errors_json = json.dumps(errors, ensure_ascii=False)
    db.commit()

    return {
        "batch_id": batch.id,
        "filename": safe_name,
        "status": batch.status,
        "rows_total": batch.rows_total,
        "rows_inserted": inserted,
        "rows_duplicates": duplicates,
        "rows_rejected": rejected,
        "errors_sample": errors,
        "errors_truncated": rejected > MAX_REPORTED_ERRORS,
    }


def import_stocks_csv(db: Session, *, content: bytes) -> dict[str, int]:
    """Import fictional stock snapshot rows into stock_levels."""
    text = _decode_csv_bytes(content)
    reader = csv.DictReader(io.StringIO(text))
    products_by_code = {p.code: p for p in db.execute(select(Product)).scalars().all()}
    stores_by_name = {s.name: s for s in db.execute(select(Store)).scalars().all()}
    updated = 0
    for row in reader:
        pcode = (row.get("produit") or "").strip()
        sname = (row.get("magasin") or "").strip()
        if pcode not in products_by_code or sname not in stores_by_name:
            continue
        qty = max(0, int(float(row.get("stock_actuel") or 0)))
        lead = max(1, int(float(row.get("delai_reappro_jours") or 5)))
        pid = products_by_code[pcode].id
        sid = stores_by_name[sname].id
        existing = db.execute(
            select(StockLevel).where(StockLevel.product_id == pid, StockLevel.store_id == sid)
        ).scalar_one_or_none()
        if existing is None:
            db.add(StockLevel(product_id=pid, store_id=sid, current_stock=qty, lead_time_days=lead))
        else:
            existing.current_stock = qty
            existing.lead_time_days = lead
        updated += 1
    db.commit()
    return {"stocks_updated": updated}
