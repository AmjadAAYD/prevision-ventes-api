"""Unit tests for strict CSV validation and deduplication."""
from __future__ import annotations

import pytest

from backend.app.services.ingestion import IngestionValidationError, import_sales_csv


def test_reject_non_csv_extension(app_ctx):
    with app_ctx["app"].state.session_factory() as db:
        with pytest.raises(IngestionValidationError) as exc:
            import_sales_csv(db, filename="ventes.exe", content=b"a,b\n1,2", uploaded_by="admin")
        assert exc.value.code == "INVALID_FILE_TYPE"
        assert exc.value.status_code == 400


def test_reject_missing_required_columns(app_ctx):
    bad = b"date,produit,quantite\n2026-01-01,PRD-009,10\n"
    with app_ctx["app"].state.session_factory() as db:
        with pytest.raises(IngestionValidationError) as exc:
            import_sales_csv(db, filename="missing.csv", content=bad, uploaded_by="admin")
        assert exc.value.code == "MISSING_COLUMNS"
        assert exc.value.status_code == 422


def test_partial_import_rejects_bad_rows_and_deduplicates(app_ctx):
    csv_bytes = (
        "date,produit,quantite,prix,magasin\n"
        "2026-11-01,PRD-099,15,30.5,Magasin-Test\n"
        "2026-11-01,PRD-099,15,30.5,Magasin-Test\n"
        "2026-13-45,PRD-099,10,30.5,Magasin-Test\n"
        "2026-11-02,PRD-099,-5,30.5,Magasin-Test\n"
        "2026-11-03,PRD-099,10,abc,Magasin-Test\n"
    ).encode("utf-8")
    with app_ctx["app"].state.session_factory() as db:
        res = import_sales_csv(db, filename="mix.csv", content=csv_bytes, uploaded_by="commercial")
    assert res["rows_inserted"] == 1
    assert res["rows_duplicates"] == 1
    assert res["rows_rejected"] == 3
    assert res["status"] == "partial"


def test_semicolon_delimiter_supported(app_ctx):
    csv_bytes = (
        "date;produit;quantite;prix;magasin\n"
        "2026-11-10;PRD-088;12;19,90;Magasin-Test\n"
    ).encode("utf-8")
    with app_ctx["app"].state.session_factory() as db:
        res = import_sales_csv(db, filename="fr.csv", content=csv_bytes, uploaded_by="commercial")
    assert res["rows_inserted"] == 1
    assert res["status"] == "ok"
