"""Automated post-load data quality and referential integrity verification."""

from __future__ import annotations

from typing import Any

from sqlalchemy import func

from app.extensions import db
from app.models import ClaimItem, Hospital, HospitalizationClaim, Patient


def verify_database_data_quality() -> dict[str, Any]:
    """Run automated data quality checks on loaded hospitalization claims."""
    total_claims = HospitalizationClaim.query.count()

    missing_required = HospitalizationClaim.query.filter(
        (HospitalizationClaim.claim_number.is_(None))
        | (HospitalizationClaim.primary_diagnosis_code.is_(None))
        | (HospitalizationClaim.admission_date.is_(None))
        | (HospitalizationClaim.discharge_date.is_(None))
    ).count()

    invalid_dates = HospitalizationClaim.query.filter(
        (HospitalizationClaim.discharge_date < HospitalizationClaim.admission_date)
        | (HospitalizationClaim.length_of_stay_days < 0)
    ).count()

    negative_amounts = HospitalizationClaim.query.filter(
        HospitalizationClaim.total_billed_amount < 0
    ).count()

    negative_items = ClaimItem.query.filter(
        (ClaimItem.quantity <= 0) | (ClaimItem.unit_price < 0) | (ClaimItem.total_price < 0)
    ).count()

    non_synthetic_claims = HospitalizationClaim.query.filter(
        HospitalizationClaim.is_synthetic.is_(False)
    ).count()

    orphaned_patients = (
        db.session.query(HospitalizationClaim.id)
        .outerjoin(Patient, Patient.id == HospitalizationClaim.patient_id)
        .filter(Patient.id.is_(None))
        .count()
    )
    orphaned_hospitals = (
        db.session.query(HospitalizationClaim.id)
        .outerjoin(Hospital, Hospital.id == HospitalizationClaim.hospital_id)
        .filter(Hospital.id.is_(None))
        .count()
    )

    duplicate_numbers = (
        db.session.query(HospitalizationClaim.claim_number)
        .group_by(HospitalizationClaim.claim_number)
        .having(func.count(HospitalizationClaim.id) > 1)
        .count()
    )

    all_passed = (
        missing_required == 0
        and invalid_dates == 0
        and negative_amounts == 0
        and negative_items == 0
        and orphaned_patients == 0
        and orphaned_hospitals == 0
        and duplicate_numbers == 0
        and non_synthetic_claims == 0
    )

    return {
        "total_claims": total_claims,
        "missing_required": missing_required,
        "invalid_dates": invalid_dates,
        "negative_amounts": negative_amounts,
        "negative_items": negative_items,
        "orphaned_patients": orphaned_patients,
        "orphaned_hospitals": orphaned_hospitals,
        "duplicate_numbers": duplicate_numbers,
        "non_synthetic_claims": non_synthetic_claims,
        "all_checks_passed": all_passed,
    }
