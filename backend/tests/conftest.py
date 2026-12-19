"""Shared pytest fixtures with isolated temporary SQLite database and trained models."""
from __future__ import annotations

import secrets
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.main import create_app
from backend.app.models import User
from backend.app.security import hash_password
from backend.app.services.forecasting import train_and_persist_models
from backend.app.services.ingestion import import_sales_csv, import_stocks_csv
from data.generate_dataset import build_clean_dataset, build_stock_snapshot


@pytest.fixture(scope="session")
def synthetic_csv_bytes() -> tuple[bytes, bytes]:
    # Compact 180-day x 2-product x 2-store panel keeps test suite fast while testing full ML pipeline
    df = build_clean_dataset(start_date="2026-01-01", num_days=180, seed=12345)
    df = df[df["produit"].isin(["PRD-001", "PRD-002"]) & df["magasin"].isin(["Magasin-Nord", "Magasin-Centre"])]
    stocks = build_stock_snapshot(df, seed=12346)
    return (
        df.to_csv(index=False).encode("utf-8"),
        stocks.to_csv(index=False).encode("utf-8"),
    )


@pytest.fixture()
def app_ctx(tmp_path: Path, synthetic_csv_bytes: tuple[bytes, bytes]):
    db_file = tmp_path / "test.db"
    artifacts_dir = tmp_path / "artifacts"
    log_file = tmp_path / "audit.jsonl"
    jwt_secret = secrets.token_urlsafe(32)
    api_key = f"tk_{secrets.token_urlsafe(16)}"

    # Ephemeral passwords generated per test session (zero hardcoded credentials)
    passwords = {
        "admin": secrets.token_urlsafe(12),
        "commercial": secrets.token_urlsafe(12),
        "stock": secrets.token_urlsafe(12),
    }

    settings = Settings(
        _env_file=None,
        app_name="PrevVentes Test",
        app_env="test",
        jwt_secret_key=jwt_secret,
        service_api_key=api_key,
        database_url=f"sqlite:///{db_file.as_posix()}",
        model_artifacts_dir=str(artifacts_dir),
        log_file=str(log_file),
        rate_limit_enabled=False,
        test_horizon_days=30,
    )
    app = create_app(settings)

    with app.state.session_factory() as db:
        for role, pwd in passwords.items():
            db.add(
                User(
                    username=role,
                    email=f"{role}@test.local",
                    password_hash=hash_password(pwd),
                    role=role,
                    is_active=True,
                )
            )
        db.commit()

        sales_b, stock_b = synthetic_csv_bytes
        import_sales_csv(db, filename="ventes_test.csv", content=sales_b, uploaded_by="admin")
        import_stocks_csv(db, content=stock_b)
        train_and_persist_models(db, settings.artifacts_path, test_horizon_days=30)

    client = TestClient(app)
    tokens: dict[str, str] = {}
    for role, pwd in passwords.items():
        resp = client.post("/api/v1/auth/login", json={"username": role, "password": pwd})
        assert resp.status_code == 200
        tokens[role] = resp.json()["data"]["access_token"]

    yield {
        "app": app,
        "client": client,
        "settings": settings,
        "tokens": tokens,
        "passwords": passwords,
        "api_key": api_key,
        "log_file": log_file,
    }
