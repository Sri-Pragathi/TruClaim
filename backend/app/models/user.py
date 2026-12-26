"""User model for TruClaim authentication foundation."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.auth.permissions import get_permissions_for_role
from app.extensions import db

VALID_ROLES = ("admin", "investigator")


class User(db.Model):
    """Application user supporting Admin and Investigator roles."""

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    full_name = db.Column(db.String(120), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(32), nullable=False, default="investigator")
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    last_login_at = db.Column(db.DateTime(timezone=True), nullable=True)

    def to_dict(self) -> dict[str, Any]:
        """Serialize safe user fields without exposing password hashes."""
        return {
            "id": self.id,
            "email": self.email,
            "full_name": self.full_name,
            "role": self.role,
            "permissions": get_permissions_for_role(self.role),
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "last_login_at": (
                self.last_login_at.isoformat() if self.last_login_at else None
            ),
        }

    def __repr__(self) -> str:
        return f"<User {self.email} role={self.role}>"
