"""Comprehensive database architecture, constraint, and integrity tests for TruClaim."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest
from flask import Flask
from sqlalchemy.exc import IntegrityError

from app.auth.security import hash_password
from app.extensions import db
from app.models import (
    AIHypothesis,
    AuditLog,
    ClaimDocument,
    ClaimItem,
    ClaimProviderLink,
    ClaimStatusHistory,
    DetectionSignal,
    DocumentExtraction,
    EvidenceRecord,
    GraphRelationshipRef,
    HealthcareProvider,
    Hospital,
    HospitalizationClaim,
    InsurancePolicy,
    Investigation,
    InvestigationActivity,
    InvestigationAssignment,
    InvestigationFinding,
    InvestigationNote,
    MLModelRegistry,
    Notification,
    Patient,
    RiskAssessment,
    User,
)


def _seed_core_entities() -> tuple[User, Patient, Hospital, HealthcareProvider, InsurancePolicy, HospitalizationClaim]:
    now = datetime.now(timezone.utc)
    investigator = User(
        full_name="Dr. Kavya Rao",
        email="kavya.rao@truclaim.org",
        password_hash=hash_password("StrongPassword123!"),
        role="investigator",
    )
    patient = Patient(
        external_patient_ref="SYN-PAT-0001",
        age_band="45-54",
        gender="female",
        region="south",
        shared_contact_hash="hash-abc-123",
    )
    hospital = Hospital(
        hospital_code="HOSP-001",
        name="Metro General Hospital",
        facility_type="acute_care",
        city="Bengaluru",
        region="south",
        bed_capacity=250,
    )
    db.session.add_all([investigator, patient, hospital])
    db.session.flush()

    provider = HealthcareProvider(
        provider_code="PROV-001",
        full_name="Dr. Ramesh Iyer",
        specialty="Cardiology",
        hospital_id=hospital.id,
        risk_tier="Low",
    )
    policy = InsurancePolicy(
        policy_number="POL-2026-001",
        patient_id=patient.id,
        insurer_name="TruShield Health",
        plan_type="Inpatient Gold",
        coverage_limit=Decimal("500000.00"),
        deductible_amount=Decimal("2500.00"),
        effective_from=date(2026, 1, 1),
        effective_to=date(2026, 12, 31),
    )
    db.session.add_all([provider, policy])
    db.session.flush()

    claim = HospitalizationClaim(
        claim_number="CLM-2026-10001",
        patient_id=patient.id,
        hospital_id=hospital.id,
        policy_id=policy.id,
        admission_date=now - timedelta(days=4),
        discharge_date=now,
        length_of_stay_days=4,
        admission_type="emergency",
        primary_diagnosis_code="I21.9",
        total_billed_amount=Decimal("123456.78"),
        approved_amount=Decimal("110000.50"),
        status="under_review",
    )
    db.session.add(claim)
    db.session.commit()
    return investigator, patient, hospital, provider, policy, claim


def test_full_domain_model_creation_and_financial_precision(app: Flask) -> None:
    with app.app_context():
        investigator, patient, _hospital, provider, _policy, claim = _seed_core_entities()

        # Verify exact Decimal precision (no float drift)
        assert claim.total_billed_amount == Decimal("123456.78")
        assert claim.approved_amount == Decimal("110000.50")

        # Verify patient safe serializer hides shared_contact_hash
        safe_patient = patient.to_safe_dict()
        assert "shared_contact_hash" not in safe_patient
        assert safe_patient["external_patient_ref"] == "SYN-PAT-0001"

        item = ClaimItem(
            claim_id=claim.id,
            item_code="ICU-DAY",
            category="room_and_board",
            description="ICU Bed Charge",
            quantity=2,
            unit_price=Decimal("25000.25"),
            total_price=Decimal("50000.50"),
        )
        link = ClaimProviderLink(
            claim_id=claim.id,
            provider_id=provider.id,
            provider_role="attending",
        )
        history = ClaimStatusHistory(
            claim_id=claim.id,
            previous_status="submitted",
            new_status="under_review",
            changed_by_id=investigator.id,
            reason="Initial triage",
        )
        doc = ClaimDocument(
            claim_id=claim.id,
            uploaded_by_id=investigator.id,
            document_type="itemized_bill",
            original_filename="bill_10001.pdf",
            storage_path="/isolated/docs/bill_10001.pdf",
            mime_type="application/pdf",
            file_size_bytes=20480,
            sha256_hash="a" * 64,
            processing_status="ocr_completed",
        )
        db.session.add_all([item, link, history, doc])
        db.session.flush()

        extraction = DocumentExtraction(
            document_id=doc.id,
            ocr_engine="tesseract",
            raw_text="Total: 123456.78",
            ocr_confidence=Decimal("0.9450"),
        )
        ml_model = MLModelRegistry(
            model_name="inpatient_rf",
            version="1.0.0",
            algorithm="RandomForestClassifier",
            is_active=True,
        )
        db.session.add_all([extraction, ml_model])
        db.session.flush()

        assessment = RiskAssessment(
            claim_id=claim.id,
            ml_model_id=ml_model.id,
            overall_score=Decimal("78.5000"),
            risk_category="High",
            model_confidence=Decimal("0.8800"),
            explanation_summary="Elevated ICU billing relative to LOS.",
        )
        db.session.add(assessment)
        db.session.flush()

        signal = DetectionSignal(
            risk_assessment_id=assessment.id,
            engine_type="rule",
            signal_code="DUP_LINE_ITEM",
            signal_name="Duplicate ICU Charge",
            score=Decimal("82.0000"),
            severity="High",
            explanation="Two identical ICU charges on same date.",
        )
        graph_ref = GraphRelationshipRef(
            claim_id=claim.id,
            risk_assessment_id=assessment.id,
            source_entity_type="patient",
            source_entity_id=patient.external_patient_ref,
            target_entity_type="provider",
            target_entity_id=provider.provider_code,
            relationship_type="treated_by",
            weight=Decimal("1.0000"),
        )
        investigation = Investigation(
            claim_id=claim.id,
            assigned_investigator_id=investigator.id,
            status="in_progress",
            priority="high",
        )
        db.session.add_all([signal, graph_ref, investigation])
        db.session.flush()

        assignment = InvestigationAssignment(
            investigation_id=investigation.id,
            investigator_id=investigator.id,
            assigned_by_id=investigator.id,
        )
        evidence = EvidenceRecord(
            investigation_id=investigation.id,
            document_id=doc.id,
            recorded_by_id=investigator.id,
            evidence_type="billing_discrepancy",
            title="Duplicate ICU line item",
            summary="Verified against uploaded itemized bill.",
        )
        finding = InvestigationFinding(
            investigation_id=investigation.id,
            author_id=investigator.id,
            finding_category="overbilling",
            disposition="pending_supervisor_review",
            rationale="Requires provider billing clarification.",
        )
        note = InvestigationNote(
            investigation_id=investigation.id,
            author_id=investigator.id,
            content="Requested itemized ICU nursing log.",
        )
        activity = InvestigationActivity(
            investigation_id=investigation.id,
            actor_id=investigator.id,
            activity_type="evidence_added",
            description="Attached itemized bill discrepancy.",
        )
        hypothesis = AIHypothesis(
            claim_id=claim.id,
            investigation_id=investigation.id,
            entry_type="hypothesis",
            content="Potential duplicate room billing on Day 2.",
            requires_verification=True,
        )
        notification = Notification(
            recipient_id=investigator.id,
            claim_id=claim.id,
            notification_type="high_risk_assigned",
            title="High-Risk Claim Assigned",
            message="CLM-2026-10001 requires review.",
        )
        db.session.add_all(
            [assignment, evidence, finding, note, activity, hypothesis, notification]
        )
        db.session.commit()

        assert len(claim.items) == 1
        assert len(claim.risk_assessments) == 1
        assert claim.investigation.id == investigation.id
        assert hypothesis.requires_verification is True
        assert notification.is_read is False


def test_unique_and_check_constraints_enforced(app: Flask) -> None:
    with app.app_context():
        _inv, patient, hospital, _prov, _pol, claim = _seed_core_entities()

        # Duplicate claim_number rejected
        dup_claim = HospitalizationClaim(
            claim_number="CLM-2026-10001",
            patient_id=patient.id,
            hospital_id=hospital.id,
            admission_date=claim.admission_date,
            discharge_date=claim.discharge_date,
            length_of_stay_days=2,
            primary_diagnosis_code="J18.9",
            total_billed_amount=Decimal("1000.00"),
            status="submitted",
        )
        db.session.add(dup_claim)
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()

        # Invalid claim status rejected by CheckConstraint
        bad_status = HospitalizationClaim(
            claim_number="CLM-2026-10002",
            patient_id=patient.id,
            hospital_id=hospital.id,
            admission_date=claim.admission_date,
            discharge_date=claim.discharge_date,
            length_of_stay_days=2,
            primary_diagnosis_code="J18.9",
            total_billed_amount=Decimal("1000.00"),
            status="invalid_status",
        )
        db.session.add(bad_status)
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()

        # Invalid risk category rejected by CheckConstraint
        bad_risk = RiskAssessment(
            claim_id=claim.id,
            overall_score=Decimal("50.0000"),
            risk_category="Extreme",
            explanation_summary="Invalid category test",
        )
        db.session.add(bad_risk)
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()

        # Missing required field (claim_number=None) rejected
        missing_req = HospitalizationClaim(
            claim_number=None,
            patient_id=patient.id,
            hospital_id=hospital.id,
            admission_date=claim.admission_date,
            discharge_date=claim.discharge_date,
            length_of_stay_days=1,
            primary_diagnosis_code="J18.9",
            total_billed_amount=Decimal("500.00"),
        )
        db.session.add(missing_req)
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()


def test_restrict_cascade_and_audit_log_preservation(app: Flask) -> None:
    with app.app_context():
        investigator, patient, _hospital, _prov, _pol, claim = _seed_core_entities()

        item = ClaimItem(
            claim_id=claim.id,
            item_code="LAB-01",
            category="laboratory",
            description="Blood Panel",
            quantity=1,
            unit_price=Decimal("500.00"),
            total_price=Decimal("500.00"),
        )
        audit = AuditLog(
            actor_id=investigator.id,
            actor_role=investigator.role,
            action="claim.reviewed",
            resource_type="claim",
            resource_id=str(claim.id),
        )
        db.session.add_all([item, audit])
        db.session.commit()
        audit_id = audit.id

        # RESTRICT prevents deleting patient with active claims
        db.session.delete(patient)
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()

        # Deleting claim cascades to claim_items
        db.session.delete(claim)
        db.session.commit()
        assert ClaimItem.query.count() == 0

        # Deleting user preserves AuditLog with actor_id set to NULL
        db.session.delete(investigator)
        db.session.commit()
        preserved = db.session.get(AuditLog, audit_id)
        assert preserved is not None
        assert preserved.actor_id is None
        assert preserved.action == "claim.reviewed"
