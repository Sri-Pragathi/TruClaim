"""Admin Dashboard analytics API and RBAC tests."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal

from flask import Flask
from flask.testing import FlaskClient

from app.auth.security import create_access_token, hash_password
from app.extensions import db
from app.models import (
    DetectionSignal,
    Hospital,
    HospitalizationClaim,
    Investigation,
    Patient,
    RiskAssessment,
    User,
)


def _make_user(app: Flask, *, email: str, role: str) -> tuple[int, str]:
    with app.app_context():
        user = User(
            full_name=f"{role.title()} Tester",
            email=email,
            password_hash=hash_password("StrongPassword123!"),
            role=role,
        )
        db.session.add(user)
        db.session.commit()
        token, _ = create_access_token(user)
        return user.id, token


def test_admin_dashboard_rbac_enforcement(app: Flask, client: FlaskClient) -> None:
    assert client.get("/api/v1/admin/dashboard").status_code == 401

    _inv_id, inv_token = _make_user(
        app, email="inv-dash@truclaim.org", role="investigator"
    )
    assert (
        client.get(
            "/api/v1/admin/dashboard",
            headers={"Authorization": f"Bearer {inv_token}"},
        ).status_code
        == 403
    )

    _admin_id, admin_token = _make_user(
        app, email="admin-dash@truclaim.org", role="admin"
    )
    bad_range = client.get(
        "/api/v1/admin/dashboard?range=invalid",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert bad_range.status_code == 400


def test_admin_dashboard_empty_database_returns_zero_aggregates(
    app: Flask, client: FlaskClient
) -> None:
    _admin_id, admin_token = _make_user(
        app, email="admin-empty@truclaim.org", role="admin"
    )

    resp = client.get(
        "/api/v1/admin/dashboard?range=30d",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["kpis"] == {
        "total_claims": 0,
        "claims_under_investigation": 0,
        "high_critical_risk_claims": 0,
        "investigations_in_progress": 0,
        "total_detection_signals": 0,
        "total_billed_amount": "0.00",
    }
    assert data["claim_trends"] == []
    assert all(item["count"] == 0 for item in data["risk_distribution"])
    assert all(item["count"] == 0 for item in data["detection_overview"])


def test_admin_dashboard_computes_real_aggregates(
    app: Flask, client: FlaskClient
) -> None:
    admin_id, admin_token = _make_user(
        app, email="admin-agg@truclaim.org", role="admin"
    )
    now = datetime.now(timezone.utc)

    with app.app_context():
        patient = Patient(
            external_patient_ref="SYN-PAT-9001",
            age_band="55-64",
            gender="male",
            region="west",
        )
        hospital = Hospital(
            hospital_code="HOSP-9001",
            name="Horizon Inpatient Center",
            facility_type="acute_care",
            city="Pune",
            region="west",
        )
        db.session.add_all([patient, hospital])
        db.session.flush()

        claim1 = HospitalizationClaim(
            claim_number="CLM-9001",
            patient_id=patient.id,
            hospital_id=hospital.id,
            admission_date=now - timedelta(days=3),
            discharge_date=now - timedelta(days=1),
            length_of_stay_days=2,
            primary_diagnosis_code="I21.9",
            total_billed_amount=Decimal("75000.25"),
            status="flagged",
        )
        claim2 = HospitalizationClaim(
            claim_number="CLM-9002",
            patient_id=patient.id,
            hospital_id=hospital.id,
            admission_date=now - timedelta(days=2),
            discharge_date=now,
            length_of_stay_days=2,
            primary_diagnosis_code="J18.9",
            total_billed_amount=Decimal("50000.25"),
            status="submitted",
        )
        db.session.add_all([claim1, claim2])
        db.session.flush()

        risk1 = RiskAssessment(
            claim_id=claim1.id,
            overall_score=Decimal("88.0000"),
            risk_category="Critical",
            explanation_summary="High severity rule match.",
        )
        risk2 = RiskAssessment(
            claim_id=claim2.id,
            overall_score=Decimal("22.0000"),
            risk_category="Low",
            explanation_summary="Within normal range.",
        )
        db.session.add_all([risk1, risk2])
        db.session.flush()

        sig1 = DetectionSignal(
            risk_assessment_id=risk1.id,
            engine_type="rule",
            signal_code="DUP_BILL",
            signal_name="Duplicate Billing",
            score=Decimal("90.0000"),
            severity="Critical",
            explanation="Duplicate charge.",
        )
        inv1 = Investigation(
            claim_id=claim1.id,
            assigned_investigator_id=admin_id,
            status="in_progress",
            priority="critical",
        )
        db.session.add_all([sig1, inv1])
        db.session.commit()

    resp = client.get(
        "/api/v1/admin/dashboard?range=30d",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["kpis"] == {
        "total_claims": 2,
        "claims_under_investigation": 1,
        "high_critical_risk_claims": 1,
        "investigations_in_progress": 1,
        "total_detection_signals": 1,
        "total_billed_amount": "125000.50",
    }
    assert len(data["claim_trends"]) == 1
    assert data["claim_trends"][0]["claims"] == 2
    assert data["claim_trends"][0]["flagged"] == 1
    assert "SYN-PAT-9001" not in str(data)
