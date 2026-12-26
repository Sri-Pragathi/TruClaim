"""Password hashing (bcrypt) and JWT token utilities."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any
import uuid

import bcrypt
import jwt
from flask import current_app

from app.models import User


def hash_password(password: str) -> str:
    """Hash a plaintext password using bcrypt with a random salt."""
    hashed = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt())
    return hashed.decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored bcrypt hash."""
    if not password or not password_hash:
        return False
    return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))


def create_access_token(user: User) -> tuple[str, int]:
    """Generate a signed HS256 JWT access token and return (token, expires_in_seconds)."""
    expires_minutes = int(
        current_app.config.get("JWT_ACCESS_TOKEN_EXPIRES_MINUTES", 60)
    )
    now = datetime.now(timezone.utc)
    exp = now + timedelta(minutes=expires_minutes)
    payload: dict[str, Any] = {
        "sub": str(user.id),
        "email": user.email,
        "role": user.role,
        "jti": uuid.uuid4().hex,
        "iat": now,
        "exp": exp,
    }
    secret = str(current_app.config["JWT_SECRET_KEY"])
    token = jwt.encode(payload, secret, algorithm="HS256")
    return token, expires_minutes * 60


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate a signed HS256 JWT access token."""
    secret = str(current_app.config["JWT_SECRET_KEY"])
    decoded: dict[str, Any] = jwt.decode(token, secret, algorithms=["HS256"])
    return decoded
