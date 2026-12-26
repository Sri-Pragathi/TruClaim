"""Hospitalization claim models, line items, provider links, and status history."""

from __future__ import annotations

from sqlalchemy import CheckConstraint, UniqueConstraint

from app.extensions import db
from app.models.base import CLAIM_STATUSES, TimestampMixin, sql_in_list, utc_now


class HospitalizationClaim(TimestampMixin, db.Model):
    """Core inpatient hospitalization insurance claim."""

    __tablename__ = "claims"
    __table_args__ = (
        CheckConstraint("length_of_stay_days >= 0", name="ck_claims_los_nonneg"),
        CheckConstraint("total_billed_amount >= 0", name="ck_claims_billed_nonneg"),
        CheckConstraint(
            "approved_amount IS NULL OR approved_amount >= 0",
            name="ck_claims_approved_nonneg",
        ),
        CheckConstraint(
            f"status IN ({sql_in_list(CLAIM_STATUSES)})",
            name="ck_claims_status_valid",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    claim_number = db.Column(db.String(64), unique=True, nullable=False, index=True)
    patient_id = db.Column(
        db.Integer,
        db.ForeignKey("patients.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    hospital_id = db.Column(
        db.Integer,
        db.ForeignKey("hospitals.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    policy_id = db.Column(
        db.Integer,
        db.ForeignKey("insurance_policies.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    admission_date = db.Column(db.DateTime(timezone=True), nullable=False)
    discharge_date = db.Column(db.DateTime(timezone=True), nullable=False)
    length_of_stay_days = db.Column(db.Integer, nullable=False)
    admission_type = db.Column(db.String(32), nullable=False, default="emergency")
    primary_diagnosis_code = db.Column(db.String(32), nullable=False, index=True)
    secondary_diagnosis_codes_json = db.Column(db.Text, nullable=True)
    procedure_codes_json = db.Column(db.Text, nullable=True)
    total_billed_amount = db.Column(db.Numeric(12, 2), nullable=False)
    approved_amount = db.Column(db.Numeric(12, 2), nullable=True)
    status = db.Column(db.String(32), nullable=False, default="submitted", index=True)
    is_synthetic = db.Column(db.Boolean, nullable=False, default=True)

    patient = db.relationship("Patient", back_populates="claims")
    hospital = db.relationship("Hospital", back_populates="claims")
    policy = db.relationship("InsurancePolicy", back_populates="claims")
    items = db.relationship(
        "ClaimItem",
        back_populates="claim",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    provider_links = db.relationship(
        "ClaimProviderLink",
        back_populates="claim",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    status_history = db.relationship(
        "ClaimStatusHistory",
        back_populates="claim",
        cascade="all, delete-orphan",
        order_by="ClaimStatusHistory.changed_at.asc()",
    )
    documents = db.relationship(
        "ClaimDocument",
        back_populates="claim",
        cascade="all, delete-orphan",
    )
    risk_assessments = db.relationship(
        "RiskAssessment",
        back_populates="claim",
        cascade="all, delete-orphan",
    )
    investigation = db.relationship(
        "Investigation",
        back_populates="claim",
        uselist=False,
        cascade="all, delete-orphan",
    )


class ClaimItem(db.Model):
    """Itemized hospitalization billing/treatment line item."""

    __tablename__ = "claim_items"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_claim_items_qty_positive"),
        CheckConstraint("unit_price >= 0", name="ck_claim_items_unit_nonneg"),
        CheckConstraint("total_price >= 0", name="ck_claim_items_total_nonneg"),
    )

    id = db.Column(db.Integer, primary_key=True)
    claim_id = db.Column(
        db.Integer,
        db.ForeignKey("claims.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    item_code = db.Column(db.String(64), nullable=False)
    category = db.Column(db.String(64), nullable=False)
    description = db.Column(db.String(255), nullable=False)
    quantity = db.Column(db.Integer, nullable=False, default=1)
    unit_price = db.Column(db.Numeric(12, 2), nullable=False)
    total_price = db.Column(db.Numeric(12, 2), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)

    claim = db.relationship("HospitalizationClaim", back_populates="items")


class ClaimProviderLink(db.Model):
    """Associates providers (attending, surgeon, billing, etc.) with a claim."""

    __tablename__ = "claim_provider_links"
    __table_args__ = (
        UniqueConstraint(
            "claim_id", "provider_id", "provider_role", name="uq_claim_provider_role"
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    claim_id = db.Column(
        db.Integer,
        db.ForeignKey("claims.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    provider_id = db.Column(
        db.Integer,
        db.ForeignKey("healthcare_providers.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    provider_role = db.Column(db.String(48), nullable=False)

    claim = db.relationship("HospitalizationClaim", back_populates="provider_links")
    provider = db.relationship("HealthcareProvider", back_populates="claim_links")


class ClaimStatusHistory(db.Model):
    """Chronological status transition log for hospitalization claims."""

    __tablename__ = "claim_status_history"
    __table_args__ = (
        CheckConstraint(
            f"new_status IN ({sql_in_list(CLAIM_STATUSES)})",
            name="ck_claim_history_new_status_valid",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    claim_id = db.Column(
        db.Integer,
        db.ForeignKey("claims.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    previous_status = db.Column(db.String(32), nullable=True)
    new_status = db.Column(db.String(32), nullable=False)
    changed_by_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reason = db.Column(db.String(255), nullable=True)
    changed_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)

    claim = db.relationship("HospitalizationClaim", back_populates="status_history")
