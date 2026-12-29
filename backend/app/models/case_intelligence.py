"""Case Intelligence, Cross-Claim Evidence Correlation & Case Risk models (Phase 21)."""

from __future__ import annotations

from sqlalchemy import CheckConstraint, UniqueConstraint

from app.extensions import db
from app.models.base import RISK_CATEGORIES, TimestampMixin, sql_in_list, utc_now

CORRELATION_VERIFICATION_STATUSES = ("unverified", "verified", "dismissed")
OBJECTIVE_STATUSES = ("pending", "in_progress", "completed", "blocked")


class InvestigationCaseClaim(db.Model):
    """Associates multiple related hospitalization claims with an Investigation case."""

    __tablename__ = "investigation_case_claims"
    __table_args__ = (
        UniqueConstraint(
            "investigation_id",
            "claim_id",
            name="uq_inv_case_claim",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    investigation_id = db.Column(
        db.Integer,
        db.ForeignKey("investigations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    claim_id = db.Column(
        db.Integer,
        db.ForeignKey("claims.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    relationship_role = db.Column(
        db.String(32), nullable=False, default="related"
    )
    link_reason = db.Column(db.Text, nullable=True)
    added_by_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    added_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)


class CaseObjective(TimestampMixin, db.Model):
    """Investigation objective & progress tracker."""

    __tablename__ = "case_objectives"
    __table_args__ = (
        CheckConstraint(
            f"status IN ({sql_in_list(OBJECTIVE_STATUSES)})",
            name="ck_case_objectives_status_valid",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    investigation_id = db.Column(
        db.Integer,
        db.ForeignKey("investigations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(24), nullable=False, default="pending")
    created_by_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    completed_at = db.Column(db.DateTime(timezone=True), nullable=True)


class EvidenceCorrelation(db.Model):
    """Deduplicated cross-claim evidence correlation record."""

    __tablename__ = "evidence_correlations"
    __table_args__ = (
        CheckConstraint(
            f"severity IN ({sql_in_list(RISK_CATEGORIES)})",
            name="ck_evidence_correlations_severity_valid",
        ),
        CheckConstraint(
            f"verification_status IN ({sql_in_list(CORRELATION_VERIFICATION_STATUSES)})",
            name="ck_evidence_correlations_verif_valid",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    investigation_id = db.Column(
        db.Integer,
        db.ForeignKey("investigations.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    correlation_uid = db.Column(db.String(128), unique=True, nullable=False, index=True)
    correlation_type = db.Column(db.String(64), nullable=False, index=True)
    related_claim_ids_json = db.Column(db.Text, nullable=False)
    related_investigation_ids_json = db.Column(db.Text, nullable=False, default="[]")
    supporting_evidence_json = db.Column(db.Text, nullable=False)
    detection_source = db.Column(db.String(64), nullable=False)
    severity = db.Column(db.String(16), nullable=False, index=True)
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


class CaseRiskAssessment(db.Model):
    """Versioned, append-only consolidated case-level risk assessment."""

    __tablename__ = "case_risk_assessments"
    __table_args__ = (
        UniqueConstraint(
            "investigation_id",
            "assessment_version",
            name="uq_case_risk_inv_version",
        ),
        CheckConstraint(
            "overall_score >= 0 AND overall_score <= 100",
            name="ck_case_risk_score_range",
        ),
        CheckConstraint(
            f"risk_category IN ({sql_in_list(RISK_CATEGORIES)})",
            name="ck_case_risk_category_valid",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    investigation_id = db.Column(
        db.Integer,
        db.ForeignKey("investigations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    assessment_version = db.Column(db.Integer, nullable=False)
    methodology_version = db.Column(
        db.String(32), nullable=False, default="case-unified-v1.0"
    )
    overall_score = db.Column(db.Numeric(6, 2), nullable=False)
    risk_category = db.Column(db.String(16), nullable=False, index=True)
    contributing_claims_json = db.Column(db.Text, nullable=False)
    correlations_summary_json = db.Column(db.Text, nullable=False)
    repeated_indicators_json = db.Column(db.Text, nullable=False)
    evidence_gaps_json = db.Column(db.Text, nullable=False)
    mitigating_factors_json = db.Column(db.Text, nullable=False)
    explanation_json = db.Column(db.Text, nullable=False)
    assessed_by_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    assessed_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utc_now, index=True
    )
