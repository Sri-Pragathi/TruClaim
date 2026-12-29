"""End-to-end integrated system QA test across Phases 1-23 (Phase 24)."""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal
import io

from flask import Flask
from flask.testing import FlaskClient

from app.auth.security import create_access_token, hash_password
from app.extensions import db
from app.models import (
    HealthcareProvider,
    Hospital,
    InsurancePolicy,
    Patient,
    User,
)


def test_full_truclaim_end_to_end_lifecycle(
    app: Flask, client: FlaskClient, tmp_path
) -> None:
    """Exercise auth, claims, rules, documents, unified/case/predictive intelligence, reports, and notifications."""
    app.config["UPLOAD_FOLDER"] = str(tmp_path)

    # 1. Seed Admin + Healthcare entities, register Investigator via public API
    with app.app_context():
        admin = User(
            full_name="QA Admin",
            email="qa-admin@truclaim.test",
            password_hash=hash_password("StrongPass123!"),
            role="admin",
            is_active=True,
        )
        db.session.add(admin)
        db.session.flush()

        patient = Patient(
            external_patient_ref="PAT-QA-001",
            age_band="55-64",
            gender="F",
            region="North",
        )
        hospital = Hospital(
            hospital_code="HOSP-QA-01",
            name="QA Regional Medical",
            facility_type="acute_care",
            city="Chicago",
            region="North",
        )
        db.session.add_all([patient, hospital])
        db.session.flush()

        provider = HealthcareProvider(
            provider_code="PROV-QA-01",
            full_name="Dr. QA Attending",
            specialty="Internal Medicine",
            hospital_id=hospital.id,
        )
        policy = InsurancePolicy(
            policy_number="POL-QA-001",
            patient_id=patient.id,
            insurer_name="TruHealth",
            plan_type="Gold",
            coverage_limit=Decimal("350000.00"),
            deductible_amount=Decimal("500.00"),
            effective_from=date(2025, 1, 1),
            effective_to=date(2026, 12, 31),
        )
        db.session.add_all([provider, policy])
        db.session.commit()

        admin_token, _ = create_access_token(admin)
        ids = {
            "patient_id": patient.id,
            "hospital_id": hospital.id,
            "provider_id": provider.id,
            "policy_id": policy.id,
        }

    admin_h = {"Authorization": f"Bearer {admin_token}"}

    # Public registration creates investigator only
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "QA Investigator",
            "email": "qa-inv@truclaim.test",
            "password": "StrongPass123!",
        },
    )
    assert reg.status_code == 201
    inv_user = reg.get_json()["user"]
    assert inv_user["role"] == "investigator"
    inv_id = inv_user["id"]

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "qa-inv@truclaim.test", "password": "StrongPass123!"},
    )
    assert login.status_code == 200
    inv_token = login.get_json()["access_token"]
    inv_h = {"Authorization": f"Bearer {inv_token}"}

    # 2. Admin creates two hospitalization claims
    c1_res = client.post(
        "/api/v1/claims",
        headers=admin_h,
        json={
            "patient_id": ids["patient_id"],
            "hospital_id": ids["hospital_id"],
            "policy_id": ids["policy_id"],
            "admission_date": datetime(2026, 6, 1, tzinfo=timezone.utc).isoformat(),
            "discharge_date": datetime(2026, 6, 8, tzinfo=timezone.utc).isoformat(),
            "admission_type": "emergency",
            "primary_diagnosis_code": "I21.9",
            "total_billed_amount": 68000.00,
            "items": [
                {
                    "item_code": "PROC-99223",
                    "description": "Inpatient critical care",
                    "category": "procedure",
                    "quantity": 1,
                    "unit_price": 68000.00,
                    "total_price": 68000.00,
                }
            ],
            "provider_links": [
                {"provider_id": ids["provider_id"], "provider_role": "attending"}
            ],
        },
    )
    assert c1_res.status_code == 201
    c1_id = c1_res.get_json()["claim"]["id"]

    c2_res = client.post(
        "/api/v1/claims",
        headers=admin_h,
        json={
            "patient_id": ids["patient_id"],
            "hospital_id": ids["hospital_id"],
            "policy_id": ids["policy_id"],
            "admission_date": datetime(2026, 6, 12, tzinfo=timezone.utc).isoformat(),
            "discharge_date": datetime(2026, 6, 19, tzinfo=timezone.utc).isoformat(),
            "admission_type": "emergency",
            "primary_diagnosis_code": "I21.9",
            "total_billed_amount": 68000.00,
            "provider_links": [
                {"provider_id": ids["provider_id"], "provider_role": "attending"}
            ],
        },
    )
    assert c2_res.status_code == 201
    c2_id = c2_res.get_json()["claim"]["id"]

    # 3. Assign claim 1 to Investigator & verify assignment creates investigation + notification
    assign_res = client.post(
        f"/api/v1/claims/{c1_id}/assign",
        headers=admin_h,
        json={"investigator_id": inv_id, "priority": "high"},
    )
    assert assign_res.status_code == 200
    investigation_id = assign_res.get_json()["claim"]["investigation_assignment"]["investigation_id"]

    # 4. Run Rule Engine + Unified Intelligence on claim 1
    rules_res = client.post(f"/api/v1/claims/{c1_id}/evaluate", headers=inv_h)
    assert rules_res.status_code == 200

    uni_res = client.post(
        f"/api/v1/claims/{c1_id}/intelligence/assess",
        headers=inv_h,
        json={},
    )
    assert uni_res.status_code == 201
    assert uni_res.get_json()["assessment_version"] == 1

    # 5. Upload synthetic PDF document & verify download
    doc_res = client.post(
        f"/api/v1/claims/{c1_id}/documents",
        headers=inv_h,
        data={
            "document_type": "itemized_bill",
            "file": (io.BytesIO(b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF"), "qa_bill.pdf", "application/pdf"),
        },
        content_type="multipart/form-data",
    )
    assert doc_res.status_code == 201
    doc_id = doc_res.get_json()["id"]
    dl_res = client.get(f"/api/v1/claims/{c1_id}/documents/{doc_id}/file", headers=inv_h)
    assert dl_res.status_code == 200

    # 6. Case Intelligence: link claim 2 (as admin since c2 is unassigned), run correlations & case risk
    link_res = client.post(
        f"/api/v1/investigations/{investigation_id}/case-claims",
        headers=admin_h,
        json={"claim_id": c2_id, "relationship_role": "corroborating"},
    )
    assert link_res.status_code == 201
    corr_res = client.post(
        f"/api/v1/investigations/{investigation_id}/correlations/run",
        headers=inv_h,
    )
    assert corr_res.status_code == 200
    assert corr_res.get_json()["newly_detected_count"] >= 2

    case_risk = client.post(
        f"/api/v1/investigations/{investigation_id}/case-risk/assess",
        headers=inv_h,
    )
    assert case_risk.status_code == 201

    # 7. Predictive Intelligence + Notifications + Logout revocation
    pred_res = client.get("/api/v1/predictive/dashboard", headers=admin_h)
    assert pred_res.status_code == 200
    assert pred_res.get_json()["coverage"]["total_claims"] == 2

    notif_res = client.get("/api/v1/notifications", headers=inv_h)
    assert notif_res.status_code == 200
    assert len(notif_res.get_json()["items"]) >= 1

    logout_res = client.post("/api/v1/auth/logout", headers=inv_h)
    assert logout_res.status_code == 200
    assert client.get("/api/v1/auth/me", headers=inv_h).status_code == 401
