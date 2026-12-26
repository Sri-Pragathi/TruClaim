"""Investigation case, assignment, evidence, findings, notes, and activity models."""

from __future__ import annotations

from sqlalchemy import CheckConstraint

from app.extensions import db
from app.models.base import (
    INVESTIGATION_PRIORITIES,
    INVESTIGATION_STATUSES,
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
    assigned_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)
    unassigned_at = db.Column(db.DateTime(timezone=True), nullable=True)

    investigation = db.relationship("Investigation", back_populates="assignments")


class EvidenceRecord(db.Model):
    """Verified evidence item linked to an investigation (distinct from AI hypotheses)."""

    __tablename__ = "evidence_records"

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
    is_verified = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)

    investigation = db.relationship("Investigation", back_populates="evidence_records")


class InvestigationFinding(TimestampMixin, db.Model):
    """Formal investigator finding and human-reviewed disposition."""

    __tablename__ = "investigation_findings"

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
    finding_category = db.Column(db.String(64), nullable=False)
    disposition = db.Column(db.String(64), nullable=False)
    rationale = db.Column(db.Text, nullable=False)
    approved_by_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    approved_at = db.Column(db.DateTime(timezone=True), nullable=True)

    investigation = db.relationship("Investigation", back_populates="findings")


class InvestigationNote(TimestampMixin, db.Model):
    """Investigator working note attached to an investigation."""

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

    investigation = db.relationship("Investigation", back_populates="notes")


class InvestigationActivity(db.Model):
    """Chronological activity timeline entry for an investigation."""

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
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)

    investigation = db.relationship("Investigation", back_populates="activities")
