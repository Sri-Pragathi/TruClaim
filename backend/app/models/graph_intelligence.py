"""Graph-based fraud network analysis persistence models."""

from __future__ import annotations

from sqlalchemy import CheckConstraint

from app.extensions import db
from app.models.base import RISK_CATEGORIES, sql_in_list, utc_now


class GraphAnalysisRun(db.Model):
    """Persisted metadata for a NetworkX fraud-network analysis execution."""

    __tablename__ = "graph_analysis_runs"

    id = db.Column(db.Integer, primary_key=True)
    run_key = db.Column(db.String(64), unique=True, nullable=False, index=True)
    triggered_by_user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    status = db.Column(db.String(24), nullable=False, default="completed")
    scope = db.Column(db.String(32), nullable=False, default="full")
    node_count = db.Column(db.Integer, nullable=False, default=0)
    edge_count = db.Column(db.Integer, nullable=False, default=0)
    component_count = db.Column(db.Integer, nullable=False, default=0)
    finding_count = db.Column(db.Integer, nullable=False, default=0)
    graph_fingerprint = db.Column(db.String(64), nullable=False, index=True)
    thresholds_json = db.Column(db.Text, nullable=True)
    summary_json = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)

    findings = db.relationship(
        "GraphNetworkFinding",
        back_populates="analysis_run",
        cascade="all, delete-orphan",
        order_by="GraphNetworkFinding.network_score.desc()",
    )


class GraphNetworkFinding(db.Model):
    """Explainable graph-based investigative finding (never confirmed fraud)."""

    __tablename__ = "graph_network_findings"
    __table_args__ = (
        CheckConstraint(
            f"risk_category IN ({sql_in_list(RISK_CATEGORIES)})",
            name="ck_graph_findings_risk_category_valid",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    finding_uid = db.Column(db.String(64), unique=True, nullable=False, index=True)
    analysis_run_id = db.Column(
        db.Integer,
        db.ForeignKey("graph_analysis_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    pattern_type = db.Column(db.String(64), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    risk_category = db.Column(db.String(16), nullable=False, index=True)
    network_score = db.Column(db.Numeric(6, 2), nullable=False)
    cluster_id = db.Column(db.String(64), nullable=True, index=True)
    involved_entities_json = db.Column(db.Text, nullable=False)
    related_claim_ids_json = db.Column(db.Text, nullable=False)
    supporting_evidence_json = db.Column(db.Text, nullable=False)
    observed_value = db.Column(db.Numeric(12, 4), nullable=False)
    threshold_value = db.Column(db.Numeric(12, 4), nullable=False)
    explanation = db.Column(db.Text, nullable=False)
    finding_fingerprint = db.Column(db.String(64), nullable=False, index=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)

    analysis_run = db.relationship("GraphAnalysisRun", back_populates="findings")
