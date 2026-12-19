"""FastAPI application factory for PrevVentes API."""
from __future__ import annotations

from time import perf_counter

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from slowapi.errors import RateLimitExceeded

from backend.app.config import Settings, get_settings
from backend.app.database import build_engine, create_session_factory, init_db
from backend.app.limiter import limiter
from backend.app.logging_utils import write_audit_event
from backend.app.responses import err, ok
from backend.app.routers import auth, evaluation, forecasts, health, imports, products, reports


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or get_settings()
    engine = build_engine(cfg.resolved_db_url)
    session_factory = create_session_factory(engine)
    init_db(engine)

    app = FastAPI(
        title=cfg.app_name,
        description=(
            "API REST intelligente de prevision des ventes commerciales avec validation CSV stricte, "
            "authentification JWT/RBAC, evaluation chronologique (baselines vs scikit-learn), "
            "intervalles empiriques et alertes de rupture de stock."
        ),
        version="1.0.0",
    )
    app.state.settings = cfg
    app.state.engine = engine
    app.state.session_factory = session_factory

    limiter.enabled = cfg.rate_limit_enabled
    app.state.limiter = limiter

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "X-API-Key"],
    )

    @app.middleware("http")
    async def audit_middleware(request: Request, call_next):
        start = perf_counter()
        response = await call_next(request)
        latency_ms = (perf_counter() - start) * 1000.0
        response.headers["X-Process-Time-Ms"] = f"{latency_ms:.2f}"

        # Record API audit entries without storing Authorization, passwords, or API keys
        if request.url.path.startswith("/api/"):
            principal = getattr(request.state, "principal", None)
            client_ip = request.client.host if request.client else "unknown"
            db = session_factory()
            try:
                write_audit_event(
                    cfg.log_path,
                    db,
                    user_id=principal.user_id if principal else None,
                    username=principal.username if principal else "anonymous",
                    role=principal.role if principal else "anonymous",
                    method=request.method,
                    path=request.url.path,
                    status_code=response.status_code,
                    latency_ms=latency_ms,
                    client_ip=client_ip,
                )
            finally:
                db.close()
        return response

    @app.exception_handler(RateLimitExceeded)
    async def rate_limit_handler(_request: Request, exc: RateLimitExceeded):
        return err(
            "RATE_LIMIT_EXCEEDED",
            f"Quota de requetes depasse ({exc.detail}). Reessayez dans un instant.",
            429,
        )

    @app.exception_handler(HTTPException)
    async def http_exception_handler(_request: Request, exc: HTTPException):
        if isinstance(exc.detail, dict):
            code = str(exc.detail.get("code", "HTTP_ERROR"))
            message = str(exc.detail.get("message", "Erreur HTTP"))
            details = exc.detail.get("details", [])
        else:
            code = "HTTP_ERROR"
            message = str(exc.detail)
            details = []
        return err(code, message, exc.status_code, details if isinstance(details, list) else [])

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(_request: Request, exc: RequestValidationError):
        clean_details = [
            {
                "loc": [str(part) for part in e.get("loc", [])],
                "msg": str(e.get("msg", "")),
                "type": str(e.get("type", "")),
            }
            for e in exc.errors()
        ]
        return err(
            "VALIDATION_ERROR",
            "Les donnees envoyees ne respectent pas le schema attendu.",
            422,
            clean_details,
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_request: Request, _exc: Exception):
        return err(
            "INTERNAL_ERROR",
            "Une erreur interne inattendue s'est produite.",
            500,
        )

    @app.get("/", tags=["Sante"], summary="Accueil de l'API")
    def root():
        return ok(
            data={
                "service": cfg.app_name,
                "version": "1.0.0",
                "docs": "/docs",
                "health": "/api/v1/health",
            },
            message="Bienvenue sur PrevVentes API",
        )

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(imports.router)
    app.include_router(products.router)
    app.include_router(forecasts.router)
    app.include_router(evaluation.router)
    app.include_router(reports.router)
    return app


app = create_app()
