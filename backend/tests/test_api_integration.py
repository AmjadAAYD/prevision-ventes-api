"""Integration tests across REST endpoints, JSON envelopes, and error codes."""
from __future__ import annotations


def test_health_and_envelope(app_ctx):
    resp = app_ctx["client"].get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert body["data"]["model_ready"] is True
    assert body["data"]["sales_rows"] > 0
    assert "X-Process-Time-Ms" in resp.headers


def test_products_stores_and_sales_report(app_ctx):
    headers = {"Authorization": f"Bearer {app_ctx['tokens']['commercial']}"}
    r_prod = app_ctx["client"].get("/api/v1/produits", headers=headers)
    assert r_prod.status_code == 200
    assert len(r_prod.json()["data"]) == 2

    r_rep = app_ctx["client"].get("/api/v1/rapports/ventes", headers=headers)
    assert r_rep.status_code == 200
    kpis = r_rep.json()["data"]["kpis"]
    assert kpis["total_quantite"] > 0
    assert kpis["total_ca_mad"] > 0

    r_bad_period = app_ctx["client"].get(
        "/api/v1/rapports/ventes?date_debut=2026-06-01&date_fin=2026-01-01",
        headers=headers,
    )
    assert r_bad_period.status_code == 422
    assert r_bad_period.json()["success"] is False


def test_import_endpoint_with_valid_and_invalid_csv(app_ctx):
    headers = {"Authorization": f"Bearer {app_ctx['tokens']['commercial']}"}
    bad = b"date,produit,quantite,prix\n2026-99-99,PRD-X,-1,bad\n"
    r_bad = app_ctx["client"].post(
        "/api/v1/donnees/importer",
        headers=headers,
        files={"file": ("bad.csv", bad, "text/csv")},
    )
    assert r_bad.status_code == 422
    assert r_bad.json()["error"]["code"] == "ALL_ROWS_REJECTED"

    good = b"date,produit,quantite,prix,magasin\n2026-10-01,PRD-NEW,20,45.0,Magasin-Nord\n"
    r_good = app_ctx["client"].post(
        "/api/v1/donnees/importer",
        headers=headers,
        files={"file": ("good.csv", good, "text/csv")},
    )
    assert r_good.status_code == 201
    assert r_good.json()["data"]["rows_inserted"] == 1


def test_forecast_create_get_export_and_404(app_ctx):
    headers = {"Authorization": f"Bearer {app_ctx['tokens']['commercial']}"}
    r_create = app_ctx["client"].post(
        "/api/v1/previsions",
        headers=headers,
        json={
            "product_code": "PRD-001",
            "store_name": "Magasin-Nord",
            "horizon_days": 14,
            "scenario": "central",
        },
    )
    assert r_create.status_code == 201
    fc = r_create.json()["data"]
    assert len(fc["points"]) == 14
    fid = fc["id"]

    r_get = app_ctx["client"].get(f"/api/v1/previsions/{fid}", headers=headers)
    assert r_get.status_code == 200
    assert r_get.json()["data"]["id"] == fid

    r_exp = app_ctx["client"].get(f"/api/v1/previsions/{fid}/export", headers=headers)
    assert r_exp.status_code == 200
    assert "text/csv" in r_exp.headers["content-type"]
    assert "quantite_prevue" in r_exp.text

    r_404 = app_ctx["client"].get("/api/v1/previsions/inexistant-id", headers=headers)
    assert r_404.status_code == 404
    assert r_404.json()["success"] is False


def test_stockout_alerts_extension(app_ctx):
    headers = {"Authorization": f"Bearer {app_ctx['tokens']['stock']}"}
    r = app_ctx["client"].post(
        "/api/v1/alertes/rupture",
        headers=headers,
        json={"horizon_days": 30, "safety_factor": 1.2},
    )
    assert r.status_code == 200
    data = r.json()["data"]
    assert len(data["alerts"]) == 4
    assert sum(data["summary"].values()) == 4
