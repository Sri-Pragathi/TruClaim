"""Authentication endpoints for TruClaim API v1."""

from __future__ import annotations

from datetime import datetime, timezone
import re

from flask import Blueprint, Response, current_app, g, jsonify, request

from app.auth.rbac import error_json, require_auth
from app.auth.security import (
    create_access_token,
    hash_password,
    verify_password,
)
from app.extensions import db
from app.models import RevokedToken, User
from app.utils.rate_limiter import rate_limit

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@auth_bp.post("/register")
@rate_limit(limit=10, window_seconds=60, scope="auth_register")
def register() -> tuple[Response, int]:
    """Register a new Investigator account (public registration never grants Admin)."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error_json(400, "bad_request", "Valid JSON request body is required.")

    requested_role = data.get("role")
    if requested_role is not None and str(requested_role).strip().lower() != "investigator":
        return error_json(
            403,
            "forbidden_role",
            "Public registration cannot assign administrative privileges.",
        )

    full_name = str(data.get("full_name") or "").strip()
    email = str(data.get("email") or "").strip().lower()
    password = data.get("password")

    if len(full_name) < 2 or len(full_name) > 120:
        return error_json(
            400,
            "validation_error",
            "Full name must be between 2 and 120 characters.",
        )

    if not email or len(email) > 255 or not EMAIL_PATTERN.match(email):
        return error_json(
            400,
            "validation_error",
            "Please provide a valid email address.",
        )

    if not isinstance(password, str) or len(password) < 8 or len(password) > 128:
        return error_json(
            400,
            "validation_error",
            "Password must be between 8 and 128 characters.",
        )

    if User.query.filter_by(email=email).first() is not None:
        return error_json(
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
@rate_limit(limit=15, window_seconds=60, scope="auth_login")
def login() -> tuple[Response, int]:
    """Authenticate an existing user and issue a JWT access token."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error_json(400, "bad_request", "Valid JSON request body is required.")

    email = str(data.get("email") or "").strip().lower()
    password = data.get("password")

    if not email or not isinstance(password, str) or not password:
        return error_json(
            400,
            "validation_error",
            "Email and password are required.",
        )

    user = User.query.filter_by(email=email).first()
    if user is None or not verify_password(password, user.password_hash):
        return error_json(
            401,
            "invalid_credentials",
            "Invalid email or password.",
        )

    if not user.is_active:
        return error_json(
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
@require_auth
def current_user() -> tuple[Response, int]:
    """Return the authenticated user's safe profile and DB-derived permissions."""
    return jsonify({"status": "ok", "user": g.current_user.to_dict()}), 200


@auth_bp.post("/logout")
@require_auth
def logout() -> tuple[Response, int]:
    """Revoke the current JWT access token."""
    jti = str(g.jwt_payload["jti"])
    if RevokedToken.query.filter_by(jti=jti).first() is None:
        db.session.add(RevokedToken(jti=jti))
        db.session.commit()

    current_app.logger.info("User logged out id=%s", g.current_user.id)
    return jsonify({"status": "ok", "message": "Successfully logged out."}), 200
