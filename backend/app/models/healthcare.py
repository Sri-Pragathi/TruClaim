"""Healthcare entity models: Patients, Hospitals, Healthcare Providers, and Policies."""

from __future__ import annotations

from typing import Any

from sqlalchemy import CheckConstraint

from app.extensions import db
from app.models.base import RISK_CATEGORIES, TimestampMixin, sql_in_list


class Patient(TimestampMixin, db.Model):
    """De-identified / synthetic patient entity (never stores real PII)."""

    __tablename__ = "patients"

    id = db.Column(db.Integer, primary_key=True)
    external_patient_ref = db.Column(db.String(64), unique=True, nullable=False, index=True)
    age_band = db.Column(db.String(32), nullable=False)
    gender = db.Column(db.String(24), nullable=False)
    region = db.Column(db.String(64), nullable=False, index=True)
    shared_contact_hash = db.Column(db.String(64), nullable=True, index=True)
    is_deleted = db.Column(db.Boolean, nullable=False, default=False)

    policies = db.relationship("InsurancePolicy", back_populates="patient", lazy="dynamic")
    claims = db.relationship("HospitalizationClaim", back_populates="patient", lazy="dynamic")

    def to_safe_dict(self) -> dict[str, Any]:
        """Serialize non-identifying patient attributes only."""
        return {
            "id": self.id,
            "external_patient_ref": self.external_patient_ref,
            "age_band": self.age_band,
            "gender": self.gender,
            "region": self.region,
        }


class Hospital(TimestampMixin, db.Model):
    """Hospital / inpatient facility entity."""

    __tablename__ = "hospitals"
    __table_args__ = (
        CheckConstraint(
            "bed_capacity IS NULL OR bed_capacity > 0",
            name="ck_hospitals_bed_capacity_positive",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    hospital_code = db.Column(db.String(64), unique=True, nullable=False, index=True)
    name = db.Column(db.String(160), nullable=False)
    facility_type = db.Column(db.String(64), nullable=False)
    city = db.Column(db.String(80), nullable=False)
    region = db.Column(db.String(64), nullable=False, index=True)
    bed_capacity = db.Column(db.Integer, nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)

    providers = db.relationship("HealthcareProvider", back_populates="hospital", lazy="dynamic")
    claims = db.relationship("HospitalizationClaim", back_populates="hospital", lazy="dynamic")


class HealthcareProvider(TimestampMixin, db.Model):
    """Attending, surgical, or billing healthcare provider."""

    __tablename__ = "healthcare_providers"
    __table_args__ = (
        CheckConstraint(
            f"risk_tier IN ({sql_in_list(RISK_CATEGORIES)})",
            name="ck_providers_risk_tier",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    provider_code = db.Column(db.String(64), unique=True, nullable=False, index=True)
    full_name = db.Column(db.String(160), nullable=False)
    specialty = db.Column(db.String(80), nullable=False)
    license_ref = db.Column(db.String(64), nullable=True)
    hospital_id = db.Column(
        db.Integer,
        db.ForeignKey("hospitals.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    risk_tier = db.Column(db.String(16), nullable=False, default="Low")
    is_active = db.Column(db.Boolean, nullable=False, default=True)

    hospital = db.relationship("Hospital", back_populates="providers")
    claim_links = db.relationship(
        "ClaimProviderLink", back_populates="provider", lazy="dynamic"
    )


class InsurancePolicy(TimestampMixin, db.Model):
    """Hospitalization insurance policy associated with a synthetic patient."""

    __tablename__ = "insurance_policies"
    __table_args__ = (
        CheckConstraint("coverage_limit >= 0", name="ck_policies_coverage_nonneg"),
        CheckConstraint("deductible_amount >= 0", name="ck_policies_deductible_nonneg"),
    )

    id = db.Column(db.Integer, primary_key=True)
    policy_number = db.Column(db.String(64), unique=True, nullable=False, index=True)
    patient_id = db.Column(
        db.Integer,
        db.ForeignKey("patients.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    insurer_name = db.Column(db.String(120), nullable=False)
    plan_type = db.Column(db.String(64), nullable=False)
    coverage_limit = db.Column(db.Numeric(12, 2), nullable=False)
    deductible_amount = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    effective_from = db.Column(db.Date, nullable=False)
    effective_to = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(32), nullable=False, default="active")

    patient = db.relationship("Patient", back_populates="policies")
    claims = db.relationship("HospitalizationClaim", back_populates="policy", lazy="dynamic")
