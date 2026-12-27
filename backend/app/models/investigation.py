"""Investigation case, assignment, evidence, findings, notes, and activity models."""

from __future__ import annotations

from sqlalchemy import CheckConstraint

from app.extensions import db
from app.models.base import (
    EVIDENCE_STATUSES,
    FINDING_STATUSES,
    INVESTIGATION_PRIORITIES,
    INVESTIGATION_STATUSES,
    RISK_CATEGORIES,
    TimestampMixin,
    sql_in_list,
    utc_now,
)


class Investigation(TimestampMixin, db.Model):
    """Investigation case linked 1-to-1 with a hospitalization claim."""

    __tablename__ = "investigations"
    __table_args__ = (
        CheckConstraint(
            f"status IN ({sql_in_list(INVESTIGATION_STATUSES)})",
            name="ck_investigations_status_valid",
        ),
        CheckConstraint(
            f"priority IN ({sql_in_list(INVESTIGATION_PRIORITIES)})",
            name="ck_investigations_priority_valid",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    claim_id = db.Column(
        db.Integer,
        db.ForeignKey("claims.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    assigned_investigator_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    status = db.Column(db.String(32), nullable=False, default="open", index=True)
    priority = db.Column(db.String(32), nullable=False, default="medium")
    escalated_to_admin = db.Column(db.Boolean, nullable=False, default=False)
    due_date = db.Column(db.DateTime(timezone=True), nullable=True, index=True)
    completion_summary = db.Column(db.Text, nullable=True)
    closed_by_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    opened_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)
    closed_at = db.Column(db.DateTime(timezone=True), nullable=True)

    claim = db.relationship("HospitalizationClaim", back_populates="investigation")
    assignments = db.relationship(
        "InvestigationAssignment",
        back_populates="investigation",
        cascade="all, delete-orphan",
    )
    evidence_records = db.relationship(
        "EvidenceRecord",
        back_populates="investigation",
        cascade="all, delete-orphan",
    )
    findings = db.relationship(
        "InvestigationFinding",
        back_populates="investigation",
        cascade="all, delete-orphan",
    )
    notes = db.relationship(
        "InvestigationNote",
        back_populates="investigation",
        cascade="all, delete-orphan",
    )
    activities = db.relationship(
        "InvestigationActivity",
        back_populates="investigation",
        cascade="all, delete-orphan",
        order_by="InvestigationActivity.created_at.asc()",
    )


class InvestigationAssignment(db.Model):
    """Assignment history for an investigation case."""

    __tablename__ = "investigation_assignments"

    id = db.Column(db.Integer, primary_key=True)
    investigation_id = db.Column(
        db.Integer,
        db.ForeignKey("investigations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    investigator_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    assigned_by_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    reason = db.Column(db.Text, nullable=True)
    assigned_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)
    unassigned_at = db.Column(db.DateTime(timezone=True), nullable=True)

    investigation = db.relationship("Investigation", back_populates="assignments")


class EvidenceRecord(db.Model):
    """Evidence item linked to an investigation (distinct from AI hypotheses)."""

    __tablename__ = "evidence_records"
    __table_args__ = (
        CheckConstraint(
            f"evidence_status IN ({sql_in_list(EVIDENCE_STATUSES)})",
            name="ck_evidence_records_status_valid",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    investigation_id = db.Column(
        db.Integer,
        db.ForeignKey("investigations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    document_id = db.Column(
        db.Integer,
        db.ForeignKey("claim_documents.id", ondelete="SET NULL"),
        nullable=True,
    )
    recorded_by_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    evidence_type = db.Column(db.String(64), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    summary = db.Column(db.Text, nullable=False)
    source_reference = db.Column(db.String(255), nullable=True)
    evidence_status = db.Column(
        db.String(24), nullable=False, default="collected", index=True
    )
    sha256_hash = db.Column(db.String(64), nullable=True, index=True)
    file_path = db.Column(db.String(512), nullable=True)
    mime_type = db.Column(db.String(128), nullable=True)
    file_size_bytes = db.Column(db.Integer, nullable=True)
    version = db.Column(db.Integer, nullable=False, default=1)
    parent_evidence_id = db.Column(
        db.Integer,
        db.ForeignKey("evidence_records.id", ondelete="SET NULL"),
        nullable=True,
    )
    reviewed_by_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reviewed_at = db.Column(db.DateTime(timezone=True), nullable=True)
    review_note = db.Column(db.Text, nullable=True)
    is_verified = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)

    investigation = db.relationship("Investigation", back_populates="evidence_records")


class InvestigationFinding(TimestampMixin, db.Model):
    """Formal investigator finding and human-reviewed disposition."""

    __tablename__ = "investigation_findings"
    __table_args__ = (
        CheckConstraint(
            f"severity IN ({sql_in_list(RISK_CATEGORIES)})",
            name="ck_inv_findings_severity_valid",
        ),
        CheckConstraint(
            f"finding_status IN ({sql_in_list(FINDING_STATUSES)})",
            name="ck_inv_findings_status_valid",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    investigation_id = db.Column(
        db.Integer,
        db.ForeignKey("investigations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    author_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    title = db.Column(db.String(200), nullable=False, default="Investigation Finding")
    finding_category = db.Column(db.String(64), nullable=False)
    severity = db.Column(db.String(16), nullable=False, default="Medium")
    disposition = db.Column(db.String(64), nullable=False)
    finding_status = db.Column(
        db.String(24), nullable=False, default="draft", index=True
    )
    rationale = db.Column(db.Text, nullable=False)
    supporting_evidence_ids_json = db.Column(db.Text, nullable=True)
    related_signal_ids_json = db.Column(db.Text, nullable=True)
    review_reason = db.Column(db.Text, nullable=True)
    approved_by_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    approved_at = db.Column(db.DateTime(timezone=True), nullable=True)

    investigation = db.relationship("Investigation", back_populates="findings")


class InvestigationNote(TimestampMixin, db.Model):
    """Investigator working note attached to an investigation (supports immutable revisions)."""

    __tablename__ = "investigation_notes"

    id = db.Column(db.Integer, primary_key=True)
    investigation_id = db.Column(
        db.Integer,
        db.ForeignKey("investigations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    author_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    note_type = db.Column(db.String(32), nullable=False, default="general")
    content = db.Column(db.Text, nullable=False)
    is_internal = db.Column(db.Boolean, nullable=False, default=True)
    revision_number = db.Column(db.Integer, nullable=False, default=1)
    parent_note_id = db.Column(
        db.Integer,
        db.ForeignKey("investigation_notes.id", ondelete="SET NULL"),
        nullable=True,
    )

    investigation = db.relationship("Investigation", back_populates="notes")


class InvestigationActivity(db.Model):
    """Immutable chronological activity timeline entry for an investigation."""

    __tablename__ = "investigation_activities"

    id = db.Column(db.Integer, primary_key=True)
    investigation_id = db.Column(
        db.Integer,
        db.ForeignKey("investigations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    actor_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    activity_type = db.Column(db.String(64), nullable=False)
    description = db.Column(db.Text, nullable=False)
    metadata_json = db.Column(db.Text, nullable=True)
    is_system_generated = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)

    investigation = db.relationship("Investigation", back_populates="activities")
