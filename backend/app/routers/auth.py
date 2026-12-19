"""Authentication, profile, and admin user/audit endpoints."""

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.database import get_db_from_app
from backend.app.limiter import limiter
from backend.app.models import User
from backend.app.responses import err, ok
from backend.app.security import (
    SELF_REGISTER_ROLES,
    AuthPrincipal,
    create_access_token,
    get_current_principal,
    hash_password,
    require_roles,
    verify_password,
)
from backend.repositories.sales_repo import list_audit_logs
from backend.schemas.auth import LoginRequest, RegisterRequest, RoleUpdateRequest

router = APIRouter(prefix="/api/v1", tags=["Authentification & Admin"])


@router.post("/auth/register", summary="Creer un compte utilisateur (commercial ou stock)")
@limiter.limit("20/minute")
def register(
    request: Request,
    payload: RegisterRequest,
    db: Session = Depends(get_db_from_app),
):
    if payload.role not in SELF_REGISTER_ROLES:
        return err("ROLE_NOT_ALLOWED", "Auto-inscription limitee aux roles commercial et stock.", 403)

    existing = db.execute(
        select(User).where((User.username == payload.username) | (User.email == payload.email))
    ).scalar_one_or_none()
    if existing is not None:
        return err("CONFLICT", "Nom d'utilisateur ou e-mail deja utilise.", 409)

    user = User(
        username=payload.username,
        email=payload.email,
        password_hash=hash_password(payload.password),
        role=payload.role,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return ok(
        data={
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "role": user.role,
        },
        message="Compte cree avec succes",
        status_code=201,
    )


@router.post("/auth/login", summary="Authentifier un utilisateur et emettre un JWT")
@limiter.limit("20/minute")
def login(
    request: Request,
    payload: LoginRequest,
    db: Session = Depends(get_db_from_app),
):
    settings = request.app.state.settings
    user = db.execute(select(User).where(User.username == payload.username)).scalar_one_or_none()
    if user is None or not user.is_active or not verify_password(payload.password, user.password_hash):
        return err("INVALID_CREDENTIALS", "Identifiants invalides.", 401)

    token, expires_in = create_access_token(
        user,
        secret_key=settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
        expire_minutes=settings.jwt_expire_minutes,
    )
    return ok(
        data={
            "access_token": token,
            "token_type": "bearer",
            "expires_in": expires_in,
            "user": {
                "id": user.id,
                "username": user.username,
                "email": user.email,
                "role": user.role,
            },
        },
        message="Authentification reussie",
    )


@router.get("/auth/me", summary="Consulter le profil de l'utilisateur connecte")
def me(principal: AuthPrincipal = Depends(get_current_principal)):
    return ok(
        data={
            "user_id": principal.user_id,
            "username": principal.username,
            "role": principal.role,
            "auth_type": principal.auth_type,
        },
        message="Profil charge",
    )


@router.get("/admin/users", summary="Lister les utilisateurs (admin uniquement)")
def admin_list_users(
    _principal: AuthPrincipal = Depends(require_roles("admin")),
    db: Session = Depends(get_db_from_app),
):
    users = db.execute(select(User).order_by(User.id)).scalars().all()
    return ok(
        data=[
            {
                "id": u.id,
                "username": u.username,
                "email": u.email,
                "role": u.role,
                "is_active": u.is_active,
                "created_at": u.created_at.isoformat(),
            }
            for u in users
        ],
        message="Liste des utilisateurs",
    )


@router.patch("/admin/users/{user_id}/role", summary="Modifier le role d'un utilisateur (admin)")
def admin_update_role(
    user_id: int,
    payload: RoleUpdateRequest,
    _principal: AuthPrincipal = Depends(require_roles("admin")),
    db: Session = Depends(get_db_from_app),
):
    user = db.execute(select(User).where(User.id == user_id)).scalar_one_or_none()
    if user is None:
        return err("NOT_FOUND", "Utilisateur introuvable.", 404)
    user.role = payload.role
    db.commit()
    return ok(data={"id": user.id, "username": user.username, "role": user.role}, message="Role mis a jour")


@router.get("/admin/audit", summary="Consulter les journaux d'audit (admin uniquement)")
def admin_audit_logs(
    limit: int = 100,
    _principal: AuthPrincipal = Depends(require_roles("admin")),
    db: Session = Depends(get_db_from_app),
):
    bounded = max(1, min(limit, 500))
    logs = list_audit_logs(db, limit=bounded)
    return ok(
        data=[
            {
                "id": log.id,
                "timestamp": log.timestamp.isoformat(),
                "username": log.username,
                "role": log.role,
                "method": log.method,
                "path": log.path,
                "status_code": log.status_code,
                "latency_ms": log.latency_ms,
                "client_ip": log.client_ip,
                "detail": log.detail,
            }
            for log in logs
        ],
        message="Journaux d'audit",
    )
