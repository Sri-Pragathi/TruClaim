"""Revoked JWT token store for server-side logout/session invalidation."""

from __future__ import annotations

from datetime import datetime, timezone

from app.extensions import db


class RevokedToken(db.Model):
    """Tracks revoked JWT token IDs (jti) after user logout."""

    __tablename__ = "revoked_tokens"

    id = db.Column(db.Integer, primary_key=True)
    jti = db.Column(db.String(64), unique=True, nullable=False, index=True)
    revoked_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    def __repr__(self) -> str:
        return f"<RevokedToken {self.jti}>"
