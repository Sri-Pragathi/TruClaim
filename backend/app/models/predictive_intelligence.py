"""Emerging Pattern Discovery & Predictive Intelligence models (Phase 22)."""

from __future__ import annotations

from sqlalchemy import CheckConstraint

from app.extensions import db
from app.models.base import RISK_CATEGORIES, sql_in_list, utc_now

PATTERN_VERIFICATION_STATUSES = ("unverified", "verified", "dismissed")
PATTERN_TRENDS = ("emerging", "increasing", "stable", "declining")


class EmergingPattern(db.Model):
    """Deduplicated recurring or emerging pattern discovered across claims."""

    __tablename__ = "emerging_patterns"
    __table_args__ = (
        CheckConstraint(
            f"severity IN ({sql_in_list(RISK_CATEGORIES)})",
            name="ck_emerging_patterns_severity_valid",
        ),
        CheckConstraint(
            f"verification_status IN ({sql_in_list(PATTERN_VERIFICATION_STATUSES)})",
            name="ck_emerging_patterns_verif_valid",
        ),
        CheckConstraint(
            f"trend IN ({sql_in_list(PATTERN_TRENDS)})",
            name="ck_emerging_patterns_trend_valid",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    pattern_uid = db.Column(db.String(128), unique=True, nullable=False, index=True)
    pattern_category = db.Column(db.String(64), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    methodology = db.Column(db.String(120), nullable=False)
    observation_period = db.Column(db.String(64), nullable=False)
    frequency = db.Column(db.Integer, nullable=False, default=1)
    severity = db.Column(db.String(16), nullable=False, index=True)
    trend = db.Column(db.String(24), nullable=False, default="emerging")
    supporting_claim_ids_json = db.Column(db.Text, nullable=False)
    supporting_evidence_json = db.Column(db.Text, nullable=False)
    explanation = db.Column(db.Text, nullable=False)
    verification_status = db.Column(
        db.String(24), nullable=False, default="unverified", index=True
    )
    verified_by_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    verified_at = db.Column(db.DateTime(timezone=True), nullable=True)
    detected_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)
