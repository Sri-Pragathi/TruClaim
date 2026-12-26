"""Centralized authentication and role-based authorization decorators."""

from __future__ import annotations

from functools import wraps
from typing import Any, Callable, TypeVar

import jwt
from flask import Response, g, jsonify, request

from app.auth.permissions import role_has_all_permissions
from app.auth.security import decode_access_token
from app.extensions import db
from app.models import RevokedToken, User
from app.services.audit_service import record_audit_event

F = TypeVar("F", bound=Callable[..., Any])


def error_json(status_code: int, error: str, message: str) -> tuple[Response, int]:
    """Return a consistent JSON error payload."""
    return (
        jsonify(
            {
                "status": "error",
                "error": error,
                "message": message,
            }
        ),
        status_code,
    )


def extract_bearer_token() -> str | None:
    """Extract JWT token from the Authorization Bearer header."""
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        return None
    token = auth_header.removeprefix("Bearer ").strip()
    return token or None


def authenticate_request() -> tuple[User | None, dict[str, Any] | None, tuple[Response, int] | None]:
    """
    Verify JWT signature, expiry, revocation status, and load the active user from DB.
    Never trusts client-supplied roles.
    """
    token = extract_bearer_token()
    if not token:
        return None, None, error_json(401, "unauthorized", "Authentication token is required.")

    try:
        payload = decode_access_token(token)
    except jwt.ExpiredSignatureError:
        return None, None, error_json(401, "token_expired", "Session has expired. Please sign in again.")
    except jwt.InvalidTokenError:
        return None, None, error_json(401, "invalid_token", "Invalid authentication token.")

    jti = payload.get("jti")
    if not jti or RevokedToken.query.filter_by(jti=str(jti)).first() is not None:
        return None, None, error_json(401, "token_revoked", "Session has been invalidated. Please sign in again.")

    try:
        user_id = int(payload.get("sub", ""))
    except (TypeError, ValueError):
        return None, None, error_json(401, "invalid_token", "Invalid authentication token.")

    user = db.session.get(User, user_id)
    if user is None or not user.is_active:
        return None, None, error_json(401, "unauthorized", "User account is unavailable.")

    g.current_user = user
    g.jwt_payload = payload
    return user, payload, None


def require_auth(func: F) -> F:
    """Require an authenticated, active user."""

    @wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        _user, _payload, err = authenticate_request()
        if err is not None:
            return err
        return func(*args, **kwargs)

    return wrapper  # type: ignore[return-value]


def require_roles(*allowed_roles: str) -> Callable[[F], F]:
    """Require an authenticated user whose DB role is in allowed_roles."""

    def decorator(func: F) -> F:
        @wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            user, _payload, err = authenticate_request()
            if err is not None or user is None:
                return err

            if user.role not in allowed_roles:
                record_audit_event(
                    action="auth.access_denied",
                    resource_type="endpoint",
                    resource_id=request.path,
                    actor_id=user.id,
                    actor_role=user.role,
                    details={"required_roles": list(allowed_roles)},
                )
                return error_json(
                    403,
                    "forbidden",
                    "You do not have permission to access this resource.",
                )
            return func(*args, **kwargs)

        return wrapper  # type: ignore[return-value]

    return decorator


def require_permissions(*required_permissions: str) -> Callable[[F], F]:
    """Require an authenticated user whose DB role grants all required permissions."""

    def decorator(func: F) -> F:
        @wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            user, _payload, err = authenticate_request()
            if err is not None or user is None:
                return err

            if not role_has_all_permissions(user.role, required_permissions):
                record_audit_event(
                    action="auth.access_denied",
                    resource_type="endpoint",
                    resource_id=request.path,
                    actor_id=user.id,
                    actor_role=user.role,
                    details={"required_permissions": list(required_permissions)},
                )
                return error_json(
                    403,
                    "forbidden",
                    "You do not have the required permissions for this action.",
                )
            return func(*args, **kwargs)

        return wrapper  # type: ignore[return-value]

    return decorator
