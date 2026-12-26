"""In-app notification model with read-status tracking."""

from __future__ import annotations

from app.extensions import db
from app.models.base import utc_now


class Notification(db.Model):
    """User-targeted notification with explicit read status."""

    __tablename__ = "notifications"

    id = db.Column(db.Integer, primary_key=True)
    recipient_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    claim_id = db.Column(
        db.Integer,
        db.ForeignKey("claims.id", ondelete="SET NULL"),
        nullable=True,
    )
    notification_type = db.Column(db.String(64), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    message = db.Column(db.Text, nullable=False)
    is_read = db.Column(db.Boolean, nullable=False, default=False, index=True)
    read_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)
