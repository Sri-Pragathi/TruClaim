"""Investigator Dashboard analytics API, RBAC, and cross-investigator isolation tests."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal

from flask import Flask
from flask.testing import FlaskClient

from app.auth.security import create_access_token, hash_password
from app.extensions import db
from app.models import (
    Hospital,
    HospitalizationClaim,
    Investigation,
    InvestigationActivity,
    Notification,
    Patient,
    RiskAssessment,
    User,
)


def _create_user(app: Flask, *, email: str, role: str) -> tuple[int, str]:
    with app.app_context():
        user = User(
            full_name=f"{role.title()} User",
            email=email,
            password_hash=hash_password("StrongPassword123!"),
            role=role,
        )
        db.session.add(user)
        db.session.commit()
        token, _ = create_access_token(user)
        return user.id, token


def test_investigator_dashboard_rbac_and_empty_db(
    app: Flask, client: FlaskClient
) -> None:
    assert client.get("/api/v1/investigator/dashboard").status_code == 401

    _admin_id, admin_token = _create_user(
        app, email="admin-invtest@truclaim.org", role="admin"
    )
    assert (
        client.get(
            "/api/v1/investigator/dashboard",
            headers={"Authorization": f"Bearer {admin_token}"},
        ).status_code
        == 403
    )

    _inv_id, inv_token = _create_user(
        app, email="inv-empty@truclaim.org", role="investigator"
    )
    resp = client.get(
        "/api/v1/investigator/dashboard",
        headers={"Authorization": f"Bearer {inv_token}"},
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["kpis"] == {
        "total_assigned_claims": 0,
        "pending_investigations": 0,
        "active_investigations": 0,
        "high_risk_assigned_claims": 0,
        "critical_risk_assigned_claims": 0,
        "completed_investigations": 0,
    }
    assert data["assigned_queue"] == []
    assert data["recent_activity"] == []
    assert data["notifications"] == []


def test_cross_investigator_data_isolation_and_analytics(
    app: Flask, client: FlaskClient
) -> None:
    inv1_id, inv1_token = _create_user(
        app, email="inv1@truclaim.org", role="investigator"
    )
    inv2_id, inv2_token = _create_user(
        app, email="inv2@truclaim.org", role="investigator"
    )
    now = datetime.now(timezone.utc)

    with app.app_context():
        patient = Patient(
            external_patient_ref="SYN-PAT-INV-1",
            age_band="65+",
            gender="female",
            region="north",
            shared_contact_hash="secret-hash-should-not-leak",
        )
        hospital = Hospital(
            hospital_code="HOSP-INV-1",
            name="Apex Medical Center",
            facility_type="acute_care",
            city="Delhi",
            region="north",
        )
        db.session.add_all([patient, hospital])
        db.session.flush()

        claim_a = HospitalizationClaim(
            claim_number="CLM-INV-A",
            patient_id=patient.id,
            hospital_id=hospital.id,
            admission_date=now - timedelta(days=5),
            discharge_date=now - timedelta(days=1),
            length_of_stay_days=4,
            primary_diagnosis_code="I21.9",
            total_billed_amount=Decimal("95000.00"),
            status="flagged",
        )
        claim_b = HospitalizationClaim(
            claim_number="CLM-INV-B",
            patient_id=patient.id,
            hospital_id=hospital.id,
            admission_date=now - timedelta(days=3),
            discharge_date=now,
            length_of_stay_days=3,
            primary_diagnosis_code="J18.9",
            total_billed_amount=Decimal("42000.00"),
            status="under_review",
        )
        db.session.add_all([claim_a, claim_b])
        db.session.flush()

        db.session.add_all(
            [
                RiskAssessment(
                    claim_id=claim_a.id,
                    overall_score=Decimal("92.0000"),
                    risk_category="Critical",
                    explanation_summary="Critical risk claim A.",
                ),
                RiskAssessment(
                    claim_id=claim_b.id,
                    overall_score=Decimal("71.0000"),
                    risk_category="High",
                    explanation_summary="High risk claim B.",
                ),
            ]
        )

        inv_a = Investigation(
            claim_id=claim_a.id,
            assigned_investigator_id=inv1_id,
            status="in_progress",
            priority="critical",
        )
        inv_b = Investigation(
            claim_id=claim_b.id,
            assigned_investigator_id=inv2_id,
            status="open",
            priority="high",
        )
        db.session.add_all([inv_a, inv_b])
        db.session.flush()

        db.session.add_all(
            [
                InvestigationActivity(
                    investigation_id=inv_a.id,
                    actor_id=inv1_id,
                    activity_type="case_opened",
                    description="Inv1 opened Claim A",
                ),
                InvestigationActivity(
                    investigation_id=inv_b.id,
                    actor_id=inv2_id,
                    activity_type="case_opened",
                    description="Inv2 opened Claim B",
                ),
                Notification(
                    recipient_id=inv1_id,
                    claim_id=claim_a.id,
                    notification_type="assigned",
                    title="Assigned CLM-INV-A",
                    message="Claim A assigned to you.",
                ),
                Notification(
                    recipient_id=inv2_id,
                    claim_id=claim_b.id,
                    notification_type="assigned",
                    title="Assigned CLM-INV-B",
                    message="Claim B assigned to you.",
                ),
            ]
        )
        db.session.commit()

    # Inv1 requests dashboard even attempting to spoof user_id query param
    resp1 = client.get(
        f"/api/v1/investigator/dashboard?user_id={inv2_id}",
        headers={"Authorization": f"Bearer {inv1_token}"},
    )
    assert resp1.status_code == 200
    d1 = resp1.get_json()
    assert d1["kpis"]["total_assigned_claims"] == 1
    assert d1["kpis"]["active_investigations"] == 1
    assert d1["kpis"]["critical_risk_assigned_claims"] == 1
    assert d1["kpis"]["high_risk_assigned_claims"] == 0
    assert [q["claim_number"] for q in d1["assigned_queue"]] == ["CLM-INV-A"]
    assert [a["description"] for a in d1["recent_activity"]] == ["Inv1 opened Claim A"]
    assert [n["title"] for n in d1["notifications"]] == ["Assigned CLM-INV-A"]
    assert "SYN-PAT-INV-1" not in str(d1)
    assert "secret-hash-should-not-leak" not in str(d1)

    # Inv2 sees only Claim B
    resp2 = client.get(
        "/api/v1/investigator/dashboard",
        headers={"Authorization": f"Bearer {inv2_token}"},
    )
    assert resp2.status_code == 200
    d2 = resp2.get_json()
    assert d2["kpis"]["total_assigned_claims"] == 1
    assert d2["kpis"]["pending_investigations"] == 1
    assert d2["kpis"]["high_risk_assigned_claims"] == 1
    assert [q["claim_number"] for q in d2["assigned_queue"]] == ["CLM-INV-B"]
