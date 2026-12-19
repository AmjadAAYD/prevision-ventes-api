"""Application configuration loaded exclusively from environment variables."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "PrevVentes API"
    app_env: str = "development"
    app_host: str = "127.0.0.1"
    app_port: int = 8000

    # Must be provided via environment or .env (never hardcoded in source)
    jwt_secret_key: str = ""
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60
    service_api_key: str = ""

    database_url: str = "sqlite:///./data/runtime/prevventes.db"
    model_artifacts_dir: str = "./artifacts"
    log_file: str = "./logs/audit.jsonl"

    cors_origins: str = "http://127.0.0.1:8501,http://localhost:8501"
    max_upload_mb: int = 5
    max_upload_rows: int = 50000
    max_forecast_horizon: int = 90
    min_history_days: int = 28
    test_horizon_days: int = 90

    rate_limit_enabled: bool = True
    rate_limit_auth: str = "20/minute"
    rate_limit_import: str = "10/minute"
    rate_limit_forecast: str = "30/minute"
    rate_limit_default: str = "120/minute"

    api_base_url: str = "http://127.0.0.1:8000"

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def resolved_db_url(self) -> str:
        if self.database_url.startswith("sqlite:///./"):
            rel = self.database_url.replace("sqlite:///./", "")
            abs_path = (PROJECT_ROOT / rel).resolve()
            abs_path.parent.mkdir(parents=True, exist_ok=True)
            return f"sqlite:///{abs_path.as_posix()}"
        return self.database_url

    @property
    def artifacts_path(self) -> Path:
        p = Path(self.model_artifacts_dir)
        if not p.is_absolute():
            p = (PROJECT_ROOT / p).resolve()
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def log_path(self) -> Path:
        p = Path(self.log_file)
        if not p.is_absolute():
            p = (PROJECT_ROOT / p).resolve()
        p.parent.mkdir(parents=True, exist_ok=True)
        return p


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
