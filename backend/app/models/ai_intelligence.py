"""AI, ML, rule/anomaly/graph signal, and explainability models."""

from __future__ import annotations

from sqlalchemy import CheckConstraint, Index, UniqueConstraint

from app.extensions import db
from app.models.base import (
    AI_HYPOTHESIS_TYPES,
    RISK_CATEGORIES,
    SIGNAL_ENGINE_TYPES,
    sql_in_list,
    utc_now,
)


class MLModelRegistry(db.Model):
    """Versioned ML and anomaly detection model registry."""

    __tablename__ = "ml_models"
    __table_args__ = (
        UniqueConstraint("model_name", "version", name="uq_ml_model_name_version"),
    )

    id = db.Column(db.Integer, primary_key=True)
    model_name = db.Column(db.String(100), nullable=False)
    version = db.Column(db.String(32), nullable=False)
    algorithm = db.Column(db.String(64), nullable=False)
    metrics_json = db.Column(db.Text, nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=False)
    lifecycle_status = db.Column(
        db.String(24), nullable=False, default="inactive", server_default="inactive"
    )
    trained_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)

    assessments = db.relationship("RiskAssessment", back_populates="ml_model")


class RiskAssessment(db.Model):
    """Explainable claim-level risk assessment across all 4 engines."""

    __tablename__ = "risk_assessments"
    __table_args__ = (
        CheckConstraint(
            "overall_score >= 0 AND overall_score <= 100",
            name="ck_risk_assessments_score_range",
        ),
        CheckConstraint(
            f"risk_category IN ({sql_in_list(RISK_CATEGORIES)})",
            name="ck_risk_assessments_category_valid",
        ),
        CheckConstraint(
            "model_confidence IS NULL OR (model_confidence >= 0 AND model_confidence <= 1)",
            name="ck_risk_assessments_confidence_range",
        ),
        Index(
            "ix_risk_assessments_claim_assessed",
            "claim_id",
            "assessed_at",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    claim_id = db.Column(
        db.Integer,
        db.ForeignKey("claims.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    ml_model_id = db.Column(
        db.Integer,
        db.ForeignKey("ml_models.id", ondelete="SET NULL"),
        nullable=True,
    )
    overall_score = db.Column(db.Numeric(6, 4), nullable=False)
    risk_category = db.Column(db.String(16), nullable=False, index=True)
    model_confidence = db.Column(db.Numeric(5, 4), nullable=True)
    explanation_summary = db.Column(db.Text, nullable=False)
    assessed_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)

    claim = db.relationship("HospitalizationClaim", back_populates="risk_assessments")
    ml_model = db.relationship("MLModelRegistry", back_populates="assessments")
    signals = db.relationship(
        "DetectionSignal",
        back_populates="risk_assessment",
        cascade="all, delete-orphan",
    )


class DetectionSignal(db.Model):
    """Individual engine detection signal (rule, ml, anomaly, or graph)."""

    __tablename__ = "detection_signals"
    __table_args__ = (
        CheckConstraint(
            f"engine_type IN ({sql_in_list(SIGNAL_ENGINE_TYPES)})",
            name="ck_detection_signals_engine_valid",
        ),
        CheckConstraint(
            f"severity IN ({sql_in_list(RISK_CATEGORIES)})",
            name="ck_detection_signals_severity_valid",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    risk_assessment_id = db.Column(
        db.Integer,
        db.ForeignKey("risk_assessments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    engine_type = db.Column(db.String(24), nullable=False, index=True)
    signal_code = db.Column(db.String(64), nullable=False)
    signal_name = db.Column(db.String(160), nullable=False)
    score = db.Column(db.Numeric(6, 4), nullable=False)
    confidence = db.Column(db.Numeric(5, 4), nullable=True)
    severity = db.Column(db.String(16), nullable=False)
    explanation = db.Column(db.Text, nullable=False)
    evidence_ref_json = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)

    risk_assessment = db.relationship("RiskAssessment", back_populates="signals")


class GraphRelationshipRef(db.Model):
    """NetworkX / Cytoscape entity relationship reference for a claim."""

    __tablename__ = "graph_relationship_refs"

    id = db.Column(db.Integer, primary_key=True)
    claim_id = db.Column(
        db.Integer,
        db.ForeignKey("claims.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    risk_assessment_id = db.Column(
        db.Integer,
        db.ForeignKey("risk_assessments.id", ondelete="SET NULL"),
        nullable=True,
    )
    analysis_run_id = db.Column(
        db.Integer,
        db.ForeignKey("graph_analysis_runs.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    source_entity_type = db.Column(db.String(32), nullable=False)
    source_entity_id = db.Column(db.String(64), nullable=False)
    target_entity_type = db.Column(db.String(32), nullable=False)
    target_entity_id = db.Column(db.String(64), nullable=False)
    relationship_type = db.Column(db.String(64), nullable=False)
    provenance_record_id = db.Column(db.String(64), nullable=True)
    weight = db.Column(db.Numeric(6, 4), nullable=False, default=1)
    explanation = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)


class AIHypothesis(db.Model):
    """AI-generated hypotheses and advisory recommendations (strictly separated from verified evidence)."""

    __tablename__ = "ai_hypotheses"
    __table_args__ = (
        CheckConstraint(
            f"entry_type IN ({sql_in_list(AI_HYPOTHESIS_TYPES)})",
            name="ck_ai_hypotheses_entry_type_valid",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    claim_id = db.Column(
        db.Integer,
        db.ForeignKey("claims.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    investigation_id = db.Column(
        db.Integer,
        db.ForeignKey("investigations.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    entry_type = db.Column(db.String(24), nullable=False)
    content = db.Column(db.Text, nullable=False)
    confidence_note = db.Column(db.String(255), nullable=True)
    requires_verification = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)
