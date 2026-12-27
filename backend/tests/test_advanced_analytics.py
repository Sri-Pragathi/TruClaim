"""Tests for Phase 16 Unified Fraud Intelligence Analytics."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal

from flask import Flask
from flask.testing import FlaskClient

from app.auth.security import create_access_token, hash_password
from app.extensions import db
from app.models import (
    ClaimProviderLink,
    DetectionSignal,
    HealthcareProvider,
    Hospital,
    HospitalizationClaim,
    Investigation,
    Patient,
    RiskAssessment,
    User,
)


def _make_user(app: Flask, *, email: str, role: str) -> tuple[int, str]:
    with app.app_context():
        u = User(
            full_name=f"{role.title()} Analytics",
            email=email,
            password_hash=hash_password("StrongPass123!"),
            role=role,
            is_active=True,
        )
        db.session.add(u)
        db.session.commit()
        token, _ = create_access_token(u)
        return u.id, token


def test_analytics_empty_db_date_validation_and_rbac(
    app: Flask, client: FlaskClient
) -> None:
    _admin_id, admin_tok = _make_user(app, email="an-admin@truclaim.org", role="admin")
    inv1_id, inv1_tok = _make_user(app, email="an-inv1@truclaim.org", role="investigator")
    _inv2_id, inv2_tok = _make_user(app, email="an-inv2@truclaim.org", role="investigator")

    # Empty database executive analytics -> honest zeros
    r_empty = client.get(
        "/api/v1/analytics/executive?range=30d",
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert r_empty.status_code == 200
    assert r_empty.get_json()["kpis"]["total_claims_processed"] == 0

    # Invalid custom range rejected
    r_bad = client.get(
        "/api/v1/analytics/executive?range=custom&start_date=2026-12-10&end_date=2026-12-01",
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert r_bad.status_code == 400

    # Investigator blocked from executive & provider analytics
    assert (
        client.get(
            "/api/v1/analytics/executive",
            headers={"Authorization": f"Bearer {inv1_tok}"},
        ).status_code
        == 403
    )
    assert (
        client.get(
            "/api/v1/analytics/providers",
            headers={"Authorization": f"Bearer {inv1_tok}"},
        ).status_code
        == 403
    )

    # Seed 1 claim with 2 repeated RiskAssessments (must NOT double-count unique claims!)
    with app.app_context():
        now = datetime.now(timezone.utc)
        p = Patient(external_patient_ref="SYN-AN-1", age_band="55-64", gender="F", region="West")
        h = Hospital(
            hospital_code="HOSP-AN-1",
            name="Summit Medical",
            facility_type="General",
            city="Denver",
            region="West",
        )
        db.session.add_all([p, h])
        db.session.flush()
        prov = HealthcareProvider(
            provider_code="PRV-AN-1",
            full_name="Dr. Analytics Hub",
            specialty="Cardiology",
            hospital_id=h.id,
        )
        db.session.add(prov)
        db.session.flush()

        claim = HospitalizationClaim(
            claim_number="CLM-AN-5001",
            patient_id=p.id,
            hospital_id=h.id,
            admission_date=now - timedelta(days=3),
            discharge_date=now - timedelta(days=1),
            length_of_stay_days=2,
            admission_type="emergency",
            primary_diagnosis_code="I21.9",
            total_billed_amount=Decimal("40000.00"),
            status="flagged",
            is_synthetic=True,
        )
        db.session.add(claim)
        db.session.flush()
        db.session.add(
            ClaimProviderLink(claim_id=claim.id, provider_id=prov.id, provider_role="attending")
        )

        # Two evaluations on the SAME claim
        ra1 = RiskAssessment(
            claim_id=claim.id,
            overall_score=Decimal("55.00"),
            risk_category="Medium",
            explanation_summary="Initial rule pass",
        )
        ra2 = RiskAssessment(
            claim_id=claim.id,
            overall_score=Decimal("82.00"),
            risk_category="High",
            explanation_summary="Updated evaluation",
        )
        db.session.add_all([ra1, ra2])
        db.session.flush()
        db.session.add(
            DetectionSignal(
                risk_assessment_id=ra2.id,
                engine_type="rule",
                signal_code="R-HIGH-AMT",
                signal_name="High Amount",
                score=Decimal("80.00"),
                severity="High",
                explanation="High billed amount",
            )
        )
        db.session.add(
            Investigation(
                claim_id=claim.id,
                assigned_investigator_id=inv1_id,
                status="in_progress",
                priority="high",
                due_date=now - timedelta(days=1),
            )
        )
        db.session.commit()

    r_exec = client.get(
        "/api/v1/analytics/executive?range=30d",
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert r_exec.status_code == 200
    exec_json = r_exec.get_json()
    assert exec_json["kpis"]["total_claims_processed"] == 1
    assert exec_json["kpis"]["high_critical_risk_claims"] == 1
    assert exec_json["kpis"]["overdue_investigations"] == 1
    # Must count ONLY latest RiskAssessment (High=1, Medium=0)
    assert exec_json["risk_intelligence"]["category_breakdown"]["High"] == 1
    assert exec_json["risk_intelligence"]["category_breakdown"]["Medium"] == 0
    assert exec_json["risk_intelligence"]["signals_by_engine"]["rule"] == 1

    r_prov = client.get(
        "/api/v1/analytics/providers?range=30d",
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert r_prov.status_code == 200
    prov_items = r_prov.get_json()["items"]
    assert len(prov_items) == 1
    assert prov_items[0]["high_value_claims"] == 1

    # Investigator isolation: inv1 sees 1 assigned claim, inv2 sees 0
    r_inv1 = client.get(
        "/api/v1/analytics/investigator?range=30d",
        headers={"Authorization": f"Bearer {inv1_tok}"},
    )
    assert r_inv1.status_code == 200
    assert r_inv1.get_json()["assigned_claims_count"] == 1
    assert r_inv1.get_json()["overdue_count"] == 1

    r_inv2 = client.get(
        "/api/v1/analytics/investigator?range=30d",
        headers={"Authorization": f"Bearer {inv2_tok}"},
    )
    assert r_inv2.status_code == 200
    assert r_inv2.get_json()["assigned_claims_count"] == 0
