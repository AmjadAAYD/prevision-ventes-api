"""AI model evaluation, scenario ordering, and insufficient-history tests."""
from __future__ import annotations


def test_evaluation_compares_baselines_and_ml_models(app_ctx):
    headers = {"Authorization": f"Bearer {app_ctx['tokens']['commercial']}"}
    r = app_ctx["client"].get("/api/v1/modeles/evaluation", headers=headers)
    assert r.status_code == 200
    data = r.json()["data"]
    names = {m["model_name"] for m in data["models"]}
    assert {"naive_s7", "moving_avg_7", "ridge", "random_forest", "hist_gb"}.issubset(names)
    sp = data["split"]
    assert sp["train_end"] < sp["test_start"]


def test_scenarios_ordered_conservateur_central_optimiste(app_ctx):
    headers = {"Authorization": f"Bearer {app_ctx['tokens']['commercial']}"}
    r = app_ctx["client"].post(
        "/api/v1/previsions/scenarios",
        headers=headers,
        json={"product_code": "PRD-001", "store_name": "Magasin-Nord", "horizons": [7, 14, 30]},
    )
    assert r.status_code == 200
    comp = r.json()["data"]["comparaison"]
    assert len(comp) == 3
    for row in comp:
        assert row["conservateur_quantite"] <= row["central_quantite"] <= row["optimiste_quantite"]


def test_insufficient_history_and_invalid_horizon(app_ctx):
    headers = {"Authorization": f"Bearer {app_ctx['tokens']['commercial']}"}
    # Insert only 10 days for a new product
    lines = ["date,produit,quantite,prix,magasin"]
    for d in range(1, 11):
        lines.append(f"2026-10-{d:02d},PRD-SHORT,12,25.0,Magasin-Nord")
    r_imp = app_ctx["client"].post(
        "/api/v1/donnees/importer",
        headers=headers,
        files={"file": ("short.csv", "\n".join(lines).encode("utf-8"), "text/csv")},
    )
    assert r_imp.status_code == 201

    r_fc = app_ctx["client"].post(
        "/api/v1/previsions",
        headers=headers,
        json={"product_code": "PRD-SHORT", "store_name": "Magasin-Nord", "horizon_days": 14},
    )
    assert r_fc.status_code == 422
    assert r_fc.json()["error"]["code"] == "INSUFFICIENT_DATA"

    # Horizon > 90 rejected by validation
    r_h = app_ctx["client"].post(
        "/api/v1/previsions",
        headers=headers,
        json={"product_code": "PRD-001", "store_name": "Magasin-Nord", "horizon_days": 365},
    )
    assert r_h.status_code == 422

    # Nonexistent product returns 404
    r_404 = app_ctx["client"].post(
        "/api/v1/previsions",
        headers=headers,
        json={"product_code": "PRD-NOPE", "store_name": "Magasin-Nord", "horizon_days": 7},
    )
    assert r_404.status_code == 404
