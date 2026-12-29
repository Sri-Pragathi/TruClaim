"""Unified Fraud Intelligence & Explainability models (Phase 20)."""

from __future__ import annotations

from sqlalchemy import CheckConstraint, UniqueConstraint

from app.extensions import db
from app.models.base import RISK_CATEGORIES, sql_in_list, utc_now


class IntelligenceConfig(db.Model):
    """Versioned, immutable-history configuration for unified risk aggregation."""

    __tablename__ = "intelligence_configs"

    id = db.Column(db.Integer, primary_key=True)
    version = db.Column(db.Integer, unique=True, nullable=False, index=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True, index=True)
    weights_json = db.Column(db.Text, nullable=False)
    thresholds_json = db.Column(db.Text, nullable=False)
    methodology_notes = db.Column(db.Text, nullable=False)
    change_reason = db.Column(db.Text, nullable=True)
    created_by_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)


class UnifiedIntelligenceAssessment(db.Model):
    """Versioned, append-only consolidated intelligence assessment per claim."""

    __tablename__ = "unified_intelligence_assessments"
    __table_args__ = (
        UniqueConstraint(
            "claim_id",
            "assessment_version",
            name="uq_unified_intel_claim_version",
        ),
        CheckConstraint(
            "overall_score >= 0 AND overall_score <= 100",
            name="ck_unified_intel_score_range",
        ),
        CheckConstraint(
            f"risk_category IN ({sql_in_list(RISK_CATEGORIES)})",
            name="ck_unified_intel_category_valid",
        ),
        CheckConstraint(
            "confidence_score IS NULL OR (confidence_score >= 0 AND confidence_score <= 1)",
            name="ck_unified_intel_confidence_range",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    claim_id = db.Column(
        db.Integer,
        db.ForeignKey("claims.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    assessment_version = db.Column(db.Integer, nullable=False)
    config_version = db.Column(db.Integer, nullable=False)
    overall_score = db.Column(db.Numeric(6, 2), nullable=False)
    risk_category = db.Column(db.String(16), nullable=False, index=True)
    confidence_score = db.Column(db.Numeric(5, 4), nullable=True)
    methodology_version = db.Column(
        db.String(32), nullable=False, default="unified-v1.0"
    )
    engine_contributions_json = db.Column(db.Text, nullable=False)
    ranked_factors_json = db.Column(db.Text, nullable=False)
    evidence_refs_json = db.Column(db.Text, nullable=False)
    missing_evidence_json = db.Column(db.Text, nullable=False)
    mitigating_factors_json = db.Column(db.Text, nullable=False)
    explanation_json = db.Column(db.Text, nullable=False)
    engine_failures_json = db.Column(db.Text, nullable=False, default="[]")
    assessed_by_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    assessed_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utc_now, index=True
    )
