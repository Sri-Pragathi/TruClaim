"""System configuration and versioned detection-rule configuration models (Phase 18)."""

from __future__ import annotations

from app.extensions import db
from app.models.base import TimestampMixin, utc_now


class SystemSetting(TimestampMixin, db.Model):
    """Admin-managed operational configuration key-value store (never stores secrets)."""

    __tablename__ = "system_settings"

    id = db.Column(db.Integer, primary_key=True)
    setting_key = db.Column(db.String(120), unique=True, nullable=False, index=True)
    setting_value = db.Column(db.Text, nullable=False)
    value_type = db.Column(db.String(24), nullable=False, default="string")
    description = db.Column(db.Text, nullable=True)
    updated_by_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )


class RuleConfiguration(TimestampMixin, db.Model):
    """Active persisted override for a registered FWA detection rule."""

    __tablename__ = "rule_configurations"

    id = db.Column(db.Integer, primary_key=True)
    rule_id = db.Column(db.String(64), unique=True, nullable=False, index=True)
    enabled = db.Column(db.Boolean, nullable=False, default=True)
    thresholds_json = db.Column(db.Text, nullable=False, default="{}")
    config_version = db.Column(db.Integer, nullable=False, default=1)
    updated_by_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )


class RuleConfigurationHistory(db.Model):
    """Immutable version history of rule configuration changes for audit & rollback."""

    __tablename__ = "rule_configuration_history"

    id = db.Column(db.Integer, primary_key=True)
    rule_id = db.Column(db.String(64), nullable=False, index=True)
    config_version = db.Column(db.Integer, nullable=False)
    enabled = db.Column(db.Boolean, nullable=False)
    thresholds_json = db.Column(db.Text, nullable=False)
    change_reason = db.Column(db.Text, nullable=True)
    changed_by_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)
