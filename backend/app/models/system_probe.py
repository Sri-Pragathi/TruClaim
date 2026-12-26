"""Minimal database connectivity probe model for Phase 1 foundation."""

from __future__ import annotations

from datetime import datetime, timezone

from app.extensions import db


class SystemProbe(db.Model):
    """Lightweight infrastructure table to verify SQLAlchemy migrations and connectivity."""

    __tablename__ = "system_probes"

    id = db.Column(db.Integer, primary_key=True)
    probe_key = db.Column(db.String(64), unique=True, nullable=False)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    def __repr__(self) -> str:
        return f"<SystemProbe {self.probe_key}>"
