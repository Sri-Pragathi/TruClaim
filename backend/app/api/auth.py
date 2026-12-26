"""Authentication endpoints for TruClaim API v1."""

from __future__ import annotations

from datetime import datetime, timezone
import re
from typing import Any

import jwt
from flask import Blueprint, Response, current_app, jsonify, request

from app.auth.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.extensions import db
from app.models import RevokedToken, User

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _auth_error(status_code: int, error: str, message: str) -> tuple[Response, int]:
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


def _extract_bearer_token() -> str | None:
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        return None
    token = auth_header.removeprefix("Bearer ").strip()
    return token or None


def _authenticate_request() -> tuple[User | None, dict[str, Any] | None, tuple[Response, int] | None]:
    token = _extract_bearer_token()
    if not token:
        return None, None, _auth_error(401, "unauthorized", "Authentication token is required.")

    try:
        payload = decode_access_token(token)
    except jwt.ExpiredSignatureError:
        return None, None, _auth_error(401, "token_expired", "Session has expired. Please sign in again.")
    except jwt.InvalidTokenError:
        return None, None, _auth_error(401, "invalid_token", "Invalid authentication token.")

    jti = payload.get("jti")
    if not jti or RevokedToken.query.filter_by(jti=str(jti)).first() is not None:
        return None, None, _auth_error(401, "token_revoked", "Session has been invalidated. Please sign in again.")

    try:
        user_id = int(payload.get("sub", ""))
    except (TypeError, ValueError):
        return None, None, _auth_error(401, "invalid_token", "Invalid authentication token.")

    user = db.session.get(User, user_id)
    if user is None or not user.is_active:
        return None, None, _auth_error(401, "unauthorized", "User account is unavailable.")

    return user, payload, None


@auth_bp.post("/register")
def register() -> tuple[Response, int]:
    """Register a new Investigator account (public registration never grants Admin)."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return _auth_error(400, "bad_request", "Valid JSON request body is required.")

    requested_role = data.get("role")
    if requested_role is not None and str(requested_role).strip().lower() != "investigator":
        return _auth_error(
            403,
            "forbidden_role",
            "Public registration cannot assign administrative privileges.",
        )

    full_name = str(data.get("full_name") or "").strip()
    email = str(data.get("email") or "").strip().lower()
    password = data.get("password")

    if len(full_name) < 2 or len(full_name) > 120:
        return _auth_error(
            400,
            "validation_error",
            "Full name must be between 2 and 120 characters.",
        )

    if not email or len(email) > 255 or not EMAIL_PATTERN.match(email):
        return _auth_error(
            400,
            "validation_error",
            "Please provide a valid email address.",
        )

    if not isinstance(password, str) or len(password) < 8 or len(password) > 128:
        return _auth_error(
            400,
            "validation_error",
            "Password must be between 8 and 128 characters.",
        )

    if User.query.filter_by(email=email).first() is not None:
        return _auth_error(
            409,
            "email_exists",
            "An account with this email address already exists.",
        )

    user = User(
        full_name=full_name,
        email=email,
        password_hash=hash_password(password),
        role="investigator",
        is_active=True,
    )
    db.session.add(user)
    db.session.commit()

    access_token, expires_in = create_access_token(user)
    current_app.logger.info("Registered new user id=%s role=%s", user.id, user.role)

    return (
        jsonify(
            {
                "status": "ok",
                "access_token": access_token,
                "token_type": "Bearer",
                "expires_in": expires_in,
                "user": user.to_dict(),
            }
        ),
        201,
    )


@auth_bp.post("/login")
def login() -> tuple[Response, int]:
    """Authenticate an existing user and issue a JWT access token."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return _auth_error(400, "bad_request", "Valid JSON request body is required.")

    email = str(data.get("email") or "").strip().lower()
    password = data.get("password")

    if not email or not isinstance(password, str) or not password:
        return _auth_error(
            400,
            "validation_error",
            "Email and password are required.",
        )

    user = User.query.filter_by(email=email).first()
    if user is None or not verify_password(password, user.password_hash):
        return _auth_error(
            401,
            "invalid_credentials",
            "Invalid email or password.",
        )

    if not user.is_active:
        return _auth_error(
            401,
            "account_inactive",
            "This account is currently inactive.",
        )

    user.last_login_at = datetime.now(timezone.utc)
    db.session.commit()

    access_token, expires_in = create_access_token(user)
    current_app.logger.info("User authenticated id=%s role=%s", user.id, user.role)

    return (
        jsonify(
            {
                "status": "ok",
                "access_token": access_token,
                "token_type": "Bearer",
                "expires_in": expires_in,
                "user": user.to_dict(),
            }
        ),
        200,
    )


@auth_bp.get("/me")
def current_user() -> tuple[Response, int]:
    """Return the authenticated user's safe profile."""
    user, _payload, err = _authenticate_request()
    if err is not None or user is None:
        return err  # type: ignore[return-value]

    return jsonify({"status": "ok", "user": user.to_dict()}), 200


@auth_bp.post("/logout")
def logout() -> tuple[Response, int]:
    """Revoke the current JWT access token."""
    user, payload, err = _authenticate_request()
    if err is not None or user is None or payload is None:
        return err  # type: ignore[return-value]

    jti = str(payload["jti"])
    if RevokedToken.query.filter_by(jti=jti).first() is None:
        db.session.add(RevokedToken(jti=jti))
        db.session.commit()

    current_app.logger.info("User logged out id=%s", user.id)
    return jsonify({"status": "ok", "message": "Successfully logged out."}), 200
