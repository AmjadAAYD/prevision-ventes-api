"""Initialize local demo environment (.env, SQLite DB, synthetic data, trained models)."""
from __future__ import annotations

import json
import secrets
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from dotenv import dotenv_values
from sqlalchemy import select


def ensure_env_file() -> dict[str, str]:
    env_path = PROJECT_ROOT / ".env"
    example_path = PROJECT_ROOT / ".env.example"
    if not env_path.exists():
        template = example_path.read_text(encoding="utf-8")
        jwt_secret = secrets.token_urlsafe(48)
        svc_key = f"pv_{secrets.token_urlsafe(24)}"
        admin_pwd = f"Adm-{secrets.token_urlsafe(9)}"
        comm_pwd = f"Com-{secrets.token_urlsafe(9)}"
        stock_pwd = f"Stk-{secrets.token_urlsafe(9)}"
        replacements = {
            "JWT_SECRET_KEY=": f"JWT_SECRET_KEY={jwt_secret}",
            "SERVICE_API_KEY=": f"SERVICE_API_KEY={svc_key}",
            "DEMO_ADMIN_PASSWORD=": f"DEMO_ADMIN_PASSWORD={admin_pwd}",
            "DEMO_COMMERCIAL_PASSWORD=": f"DEMO_COMMERCIAL_PASSWORD={comm_pwd}",
            "DEMO_STOCK_PASSWORD=": f"DEMO_STOCK_PASSWORD={stock_pwd}",
        }
        lines = []
        for line in template.splitlines():
            lines.append(replacements.get(line, line))
        env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print("Created .env with freshly generated local secret and demo credentials.")

    vals = {k: (v or "") for k, v in dotenv_values(env_path).items()}
    return vals


def main() -> None:
    env_vals = ensure_env_file()

    # Load fresh settings after ensuring .env exists
    from backend.app.config import get_settings
    from backend.app.database import build_engine, create_session_factory, init_db
    from backend.app.models import User
    from backend.app.security import hash_password
    from backend.app.services.forecasting import train_and_persist_models
    from backend.app.services.ingestion import import_sales_csv, import_stocks_csv
    from backend.app.main import create_app

    get_settings.cache_clear()
    settings = get_settings()

    engine = build_engine(settings.resolved_db_url)
    SessionLocal = create_session_factory(engine)
    init_db(engine)

    demo_accounts = [
        ("admin", "admin@prevventes.local", env_vals.get("DEMO_ADMIN_PASSWORD", ""), "admin"),
        ("commercial", "commercial@prevventes.local", env_vals.get("DEMO_COMMERCIAL_PASSWORD", ""), "commercial"),
        ("stock", "stock@prevventes.local", env_vals.get("DEMO_STOCK_PASSWORD", ""), "stock"),
    ]

    with SessionLocal() as db:
        for username, email, pwd, role in demo_accounts:
            if not pwd:
                raise RuntimeError(f"Missing demo password in .env for role '{role}'.")
            existing = db.execute(select(User).where(User.username == username)).scalar_one_or_none()
            if existing is None:
                db.add(
                    User(
                        username=username,
                        email=email,
                        password_hash=hash_password(pwd),
                        role=role,
                        is_active=True,
                    )
                )
        db.commit()

        sales_csv = (PROJECT_ROOT / "data" / "ventes_demo.csv").read_bytes()
        imp = import_sales_csv(
            db,
            filename="ventes_demo.csv",
            content=sales_csv,
            uploaded_by="admin",
            max_upload_mb=settings.max_upload_mb,
            max_rows=settings.max_upload_rows,
        )
        print(
            f"Sales import: inserted={imp['rows_inserted']}, "
            f"duplicates={imp['rows_duplicates']}, rejected={imp['rows_rejected']}"
        )

        stocks_csv = (PROJECT_ROOT / "data" / "stocks_demo.csv").read_bytes()
        stk = import_stocks_csv(db, content=stocks_csv)
        print(f"Stocks updated: {stk['stocks_updated']}")

        report = train_and_persist_models(
            db,
            settings.artifacts_path,
            test_horizon_days=settings.test_horizon_days,
        )
        eval_out = PROJECT_ROOT / "docs" / "evaluation_results.json"
        eval_out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Best model: {report['best_model_label']} ({report['best_model']})")
        for m in report["models"]:
            mt = m["metrics"]
            print(
                f"  - {m['label']:30s} MAE={mt['mae']:.3f}  RMSE={mt['rmse']:.3f}  "
                f"WAPE={mt['wape']:.2f}%  R2={mt['r2']:.4f}"
            )

    # Export OpenAPI specification
    app = create_app(settings)
    openapi_path = PROJECT_ROOT / "docs" / "openapi.json"
    openapi_path.write_text(json.dumps(app.openapi(), ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Exported OpenAPI spec to {openapi_path}")

    print("\nLocal demo accounts (stored ONLY in your gitignored .env):")
    print("  admin      -> DEMO_ADMIN_PASSWORD")
    print("  commercial -> DEMO_COMMERCIAL_PASSWORD")
    print("  stock      -> DEMO_STOCK_PASSWORD")


if __name__ == "__main__":
    main()
