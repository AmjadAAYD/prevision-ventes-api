"""Security helpers: Argon2 hashing, JWT tokens, optional API key, RBAC."""

import hashlib
import hmac
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.database import get_db_from_app
from backend.app.models import User

VALID_ROLES = {"admin", "commercial", "stock"}
SELF_REGISTER_ROLES = {"commercial", "stock"}

_ph = PasswordHasher()
_bearer = HTTPBearer(auto_error=False)


@dataclass
class AuthPrincipal:
    user_id: int | None
    username: str
    role: str
    auth_type: str


def hash_password(plain_password: str) -> str:
    return _ph.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    try:
        return _ph.verify(password_hash, plain_password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def create_access_token(
    user: User,
    secret_key: str,
    algorithm: str = "HS256",
    expire_minutes: int = 60,
) -> tuple[str, int]:
    if not secret_key:
        raise RuntimeError("JWT_SECRET_KEY is not configured in environment.")
    now = datetime.now(timezone.utc)
    exp = now + timedelta(minutes=expire_minutes)
    payload = {
        "sub": str(user.id),
        "username": user.username,
        "role": user.role,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
        "jti": str(uuid4()),
    }
    token = jwt.encode(payload, secret_key, algorithm=algorithm)
    return token, expire_minutes * 60


def decode_access_token(token: str, secret_key: str, algorithm: str = "HS256") -> dict:
    return jwt.decode(token, secret_key, algorithms=[algorithm])


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def verify_service_api_key(provided: str, expected_plain: str) -> bool:
    if not expected_plain or not provided:
        return False
    return hmac.compare_digest(_digest(provided), _digest(expected_plain))


def get_current_principal(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db_from_app),
) -> AuthPrincipal:
    settings = request.app.state.settings

    # 1. Service API key support (read-only/service integration, never admin)
    api_key = request.headers.get("X-API-Key")
    if api_key is not None:
        if verify_service_api_key(api_key, settings.service_api_key):
            principal = AuthPrincipal(
                user_id=None,
                username="service-client",
                role="commercial",
                auth_type="api_key",
            )
            request.state.principal = principal
            return principal
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "INVALID_API_KEY", "message": "Cle API invalide."},
        )

    # 2. JWT Bearer token
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "AUTH_REQUIRED", "message": "Authentification requise (Bearer JWT ou X-API-Key)."},
        )

    if not settings.jwt_secret_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"code": "AUTH_CONFIG_ERROR", "message": "Configuration JWT absente."},
        )

    try:
        payload = decode_access_token(
            credentials.credentials,
            settings.jwt_secret_key,
            settings.jwt_algorithm,
        )
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "TOKEN_EXPIRED", "message": "Jeton JWT expire."},
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "INVALID_TOKEN", "message": "Jeton JWT invalide."},
        )

    try:
        user_id = int(payload["sub"])
    except (KeyError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "INVALID_TOKEN", "message": "Identifiant de jeton invalide."},
        )

    user = db.execute(select(User).where(User.id == user_id)).scalar_one_or_none()
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "USER_INACTIVE", "message": "Compte inexistant ou desactive."},
        )

    principal = AuthPrincipal(
        user_id=user.id,
        username=user.username,
        role=user.role,
        auth_type="jwt",
    )
    request.state.principal = principal
    return principal


def require_roles(*allowed_roles: str):
    allowed = set(allowed_roles)

    def _checker(principal: AuthPrincipal = Depends(get_current_principal)) -> AuthPrincipal:
        if principal.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "code": "FORBIDDEN",
                    "message": f"Role '{principal.role}' non autorise pour cette operation.",
                },
            )
        return principal

    return _checker
