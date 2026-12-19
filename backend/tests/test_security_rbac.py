"""Security tests: auth, RBAC, API key, rate limiting, and secret-free logs."""
from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone

import jwt
from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.main import create_app


def test_unauthenticated_and_invalid_token_rejected(app_ctx):
    c = app_ctx["client"]
    assert c.get("/api/v1/produits").status_code == 401
    assert c.get("/api/v1/produits", headers={"Authorization": "Bearer fake.invalid.jwt"}).status_code == 401

    # Expired token
    expired = jwt.encode(
        {
            "sub": "1",
            "exp": int((datetime.now(timezone.utc) - timedelta(minutes=5)).timestamp()),
        },
        app_ctx["settings"].jwt_secret_key,
        algorithm="HS256",
    )
    r_exp = c.get("/api/v1/produits", headers={"Authorization": f"Bearer {expired}"})
    assert r_exp.status_code == 401
    assert r_exp.json()["error"]["code"] == "TOKEN_EXPIRED"


def test_api_key_auth_valid_and_invalid(app_ctx):
    c = app_ctx["client"]
    r_bad = c.get("/api/v1/produits", headers={"X-API-Key": "wrong_key"})
    assert r_bad.status_code == 401

    r_ok = c.get("/api/v1/produits", headers={"X-API-Key": app_ctx["api_key"]})
    assert r_ok.status_code == 200


def test_rbac_enforcement(app_ctx):
    c = app_ctx["client"]
    stock_h = {"Authorization": f"Bearer {app_ctx['tokens']['stock']}"}
    comm_h = {"Authorization": f"Bearer {app_ctx['tokens']['commercial']}"}
    admin_h = {"Authorization": f"Bearer {app_ctx['tokens']['admin']}"}

    # Stock role cannot import sales or access admin endpoints
    r_imp = c.post(
        "/api/v1/donnees/importer",
        headers=stock_h,
        files={"file": ("x.csv", b"date,produit,quantite,prix\n2026-01-01,PRD-1,1,10\n", "text/csv")},
    )
    assert r_imp.status_code == 403

    # Commercial cannot retrain or inspect audit logs
    assert c.post("/api/v1/modeles/entrainer", headers=comm_h).status_code == 403
    assert c.get("/api/v1/admin/audit", headers=comm_h).status_code == 403
    assert c.get("/api/v1/admin/users", headers=comm_h).status_code == 403

    # Admin can inspect audit logs
    assert c.get("/api/v1/admin/audit", headers=admin_h).status_code == 200


def test_self_register_cannot_request_admin(app_ctx):
    r = app_ctx["client"].post(
        "/api/v1/auth/register",
        json={
            "username": "intruder",
            "email": "intruder@test.local",
            "password": secrets.token_urlsafe(12),
            "role": "admin",
        },
    )
    assert r.status_code == 422


def test_no_secrets_in_audit_log(app_ctx):
    c = app_ctx["client"]
    c.get("/api/v1/produits", headers={"Authorization": f"Bearer {app_ctx['tokens']['commercial']}"})
    c.get("/api/v1/produits", headers={"X-API-Key": app_ctx["api_key"]})
    log_text = app_ctx["log_file"].read_text(encoding="utf-8")
    assert app_ctx["tokens"]["commercial"] not in log_text
    assert app_ctx["api_key"] not in log_text
    for pwd in app_ctx["passwords"].values():
        assert pwd not in log_text


def test_rate_limit_returns_429(tmp_path):
    settings = Settings(
        _env_file=None,
        app_name="RateTest",
        jwt_secret_key=secrets.token_urlsafe(32),
        database_url=f"sqlite:///{(tmp_path / 'rl.db').as_posix()}",
        model_artifacts_dir=str(tmp_path / "art"),
        log_file=str(tmp_path / "rl.jsonl"),
        rate_limit_enabled=True,
    )
    app = create_app(settings)
    client = TestClient(app)
    codes = []
    for _ in range(25):
        r = client.post("/api/v1/auth/login", json={"username": "nobody", "password": "wrong"})
        codes.append(r.status_code)
    assert 429 in codes
