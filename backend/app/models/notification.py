"""In-app notification model with severity, deduplication, and read-status tracking."""

from __future__ import annotations

from sqlalchemy import CheckConstraint, Index

from app.extensions import db
from app.models.base import NOTIFICATION_SEVERITIES, sql_in_list, utc_now


class Notification(db.Model):
    """User-targeted notification with severity, navigation link, and deduplication."""

    __tablename__ = "notifications"
    __table_args__ = (
        CheckConstraint(
            f"severity IN ({sql_in_list(NOTIFICATION_SEVERITIES)})",
            name="ck_notifications_severity_valid",
        ),
        Index(
            "ix_notifications_recipient_dismiss_read",
            "recipient_id",
            "is_dismissed",
            "is_read",
        ),
    )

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
    investigation_id = db.Column(
        db.Integer,
        db.ForeignKey("investigations.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    notification_type = db.Column(db.String(64), nullable=False)
    severity = db.Column(
        db.String(24),
        nullable=False,
        default="Informational",
        server_default="Informational",
        index=True,
    )
    title = db.Column(db.String(200), nullable=False)
    message = db.Column(db.Text, nullable=False)
    target_url = db.Column(db.String(255), nullable=True)
    dedup_key = db.Column(db.String(128), nullable=True, index=True)
    is_read = db.Column(db.Boolean, nullable=False, default=False, index=True)
    is_dismissed = db.Column(
        db.Boolean, nullable=False, default=False, server_default=db.false()
    )
    read_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)
