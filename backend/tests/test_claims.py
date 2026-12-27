"""Comprehensive Claims Management API, lifecycle, assignment, and RBAC tests."""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal

from flask import Flask
from flask.testing import FlaskClient

from app.auth.security import create_access_token, hash_password
from app.extensions import db
from app.models import (
    AuditLog,
    HealthcareProvider,
    Hospital,
    InsurancePolicy,
    Patient,
    User,
)


def _setup_actors_and_refs(
    app: Flask,
) -> dict[str, object]:
    with app.app_context():
        admin = User(
            full_name="Claims Admin",
            email="claims-admin@truclaim.org",
            password_hash=hash_password("StrongPassword123!"),
            role="admin",
        )
        inv1 = User(
            full_name="Investigator One",
            email="claims-inv1@truclaim.org",
            password_hash=hash_password("StrongPassword123!"),
            role="investigator",
        )
        inv2 = User(
            full_name="Investigator Two",
            email="claims-inv2@truclaim.org",
            password_hash=hash_password("StrongPassword123!"),
            role="investigator",
        )
        patient = Patient(
            external_patient_ref="SYN-CLM-PAT-1",
            age_band="45-54",
            gender="female",
            region="south",
            shared_contact_hash="hidden-hash",
        )
        hospital = Hospital(
            hospital_code="HOSP-CLM-1",
            name="Metro Inpatient Hospital",
            facility_type="acute_care",
            city="Bengaluru",
            region="south",
        )
        db.session.add_all([admin, inv1, inv2, patient, hospital])
        db.session.flush()

        provider = HealthcareProvider(
            provider_code="PROV-CLM-1",
            full_name="Dr. Asha Menon",
            specialty="Cardiology",
            hospital_id=hospital.id,
        )
        policy = InsurancePolicy(
            policy_number="POL-CLM-1",
            patient_id=patient.id,
            insurer_name="TruShield",
            plan_type="Inpatient",
            coverage_limit=Decimal("300000.00"),
            deductible_amount=Decimal("1000.00"),
            effective_from=date(2026, 1, 1),
            effective_to=date(2026, 12, 31),
        )
        db.session.add_all([provider, policy])
        db.session.commit()

        admin_tok, _ = create_access_token(admin)
        inv1_tok, _ = create_access_token(inv1)
        inv2_tok, _ = create_access_token(inv2)
        return {
            "admin_tok": admin_tok,
            "inv1_id": inv1.id,
            "inv1_tok": inv1_tok,
            "inv2_id": inv2.id,
            "inv2_tok": inv2_tok,
            "patient_id": patient.id,
            "hospital_id": hospital.id,
            "provider_id": provider.id,
            "policy_id": policy.id,
        }


def test_claim_creation_validation_and_duplicate_protection(
    app: Flask, client: FlaskClient
) -> None:
    ctx = _setup_actors_and_refs(app)
    admin_headers = {"Authorization": f"Bearer {ctx['admin_tok']}"}
    inv_headers = {"Authorization": f"Bearer {ctx['inv1_tok']}"}

    valid_payload = {
        "patient_id": ctx["patient_id"],
        "hospital_id": ctx["hospital_id"],
        "policy_id": ctx["policy_id"],
        "admission_date": "2026-10-01T00:00:00Z",
        "discharge_date": "2026-10-05T00:00:00Z",
        "admission_type": "emergency",
        "primary_diagnosis_code": "I21.9",
        "total_billed_amount": "64250.50",
        "provider_links": [{"provider_id": ctx["provider_id"], "provider_role": "attending"}],
        "items": [
            {
                "item_code": "ICU-1",
                "category": "room_and_board",
                "description": "ICU Stay",
                "quantity": 2,
                "unit_price": "15000.00",
            }
        ],
    }

    # Investigator cannot create claims
    assert client.post("/api/v1/claims", headers=inv_headers, json=valid_payload).status_code == 403

    # Invalid dates (discharge before admission)
    bad_dates = {**valid_payload, "discharge_date": "2026-09-28T00:00:00Z"}
    assert client.post("/api/v1/claims", headers=admin_headers, json=bad_dates).status_code == 400

    # Negative amount
    bad_amt = {**valid_payload, "total_billed_amount": "-100.00"}
    assert client.post("/api/v1/claims", headers=admin_headers, json=bad_amt).status_code == 400

    # Missing patient
    bad_patient = {**valid_payload, "patient_id": 99999}
    assert client.post("/api/v1/claims", headers=admin_headers, json=bad_patient).status_code == 404

    # Valid creation
    resp = client.post("/api/v1/claims", headers=admin_headers, json=valid_payload)
    assert resp.status_code == 201
    claim = resp.get_json()["claim"]
    assert claim["claim_number"].startswith("CLM-")
    assert claim["status"] == "submitted"
    assert claim["hospitalization"]["length_of_stay_days"] == 4
    assert claim["financials"]["total_billed_amount"] == "64250.50"
    assert len(claim["items"]) == 1
    assert len(claim["status_history"]) == 1
    assert "shared_contact_hash" not in str(claim)

    # Duplicate submission blocked (409)
    dup_resp = client.post("/api/v1/claims", headers=admin_headers, json=valid_payload)
    assert dup_resp.status_code == 409
    assert dup_resp.get_json()["error"] == "duplicate_claim"


def test_claim_listing_editing_lifecycle_assignment_and_isolation(
    app: Flask, client: FlaskClient
) -> None:
    ctx = _setup_actors_and_refs(app)
    admin_headers = {"Authorization": f"Bearer {ctx['admin_tok']}"}
    inv1_headers = {"Authorization": f"Bearer {ctx['inv1_tok']}"}
    inv2_headers = {"Authorization": f"Bearer {ctx['inv2_tok']}"}

    # Create two claims as Admin
    c1 = client.post(
        "/api/v1/claims",
        headers=admin_headers,
        json={
            "patient_id": ctx["patient_id"],
            "hospital_id": ctx["hospital_id"],
            "admission_date": "2026-10-01T00:00:00Z",
            "discharge_date": "2026-10-03T00:00:00Z",
            "primary_diagnosis_code": "I21.9",
            "total_billed_amount": "32000.00",
        },
    ).get_json()["claim"]

    c2 = client.post(
        "/api/v1/claims",
        headers=admin_headers,
        json={
            "patient_id": ctx["patient_id"],
            "hospital_id": ctx["hospital_id"],
            "admission_date": "2026-10-10T00:00:00Z",
            "discharge_date": "2026-10-14T00:00:00Z",
            "primary_diagnosis_code": "J18.9",
            "total_billed_amount": "55000.00",
        },
    ).get_json()["claim"]

    # Admin lists, searches, filters, sorts, and paginates
    list_all = client.get(
        f"/api/v1/claims?search={c1['claim_number']}&sort_by=total_billed_amount&sort_dir=asc&page=1&per_page=5",
        headers=admin_headers,
    )
    assert list_all.status_code == 200
    assert list_all.get_json()["pagination"]["total"] == 1
    assert list_all.get_json()["claims"][0]["id"] == c1["id"]

    # Protected field modification blocked
    bad_edit = client.patch(
        f"/api/v1/claims/{c1['id']}",
        headers=admin_headers,
        json={"status": "approved"},
    )
    assert bad_edit.status_code == 400

    # Permitted field edit works
    ok_edit = client.patch(
        f"/api/v1/claims/{c1['id']}",
        headers=admin_headers,
        json={"total_billed_amount": "34500.00"},
    )
    assert ok_edit.status_code == 200
    assert ok_edit.get_json()["claim"]["financials"]["total_billed_amount"] == "34500.00"

    # Assign c1 to inv1 and c2 to inv2
    assign1 = client.post(
        f"/api/v1/claims/{c1['id']}/assign",
        headers=admin_headers,
        json={"investigator_id": ctx["inv1_id"], "priority": "high"},
    )
    assert assign1.status_code == 200
    assert (
        assign1.get_json()["claim"]["investigation_assignment"]["assigned_investigator"]["id"]
        == ctx["inv1_id"]
    )

    client.post(
        f"/api/v1/claims/{c2['id']}/assign",
        headers=admin_headers,
        json={"investigator_id": ctx["inv2_id"], "priority": "medium"},
    )

    # Cross-investigator isolation: inv1 sees only c1, blocked from c2
    inv1_list = client.get("/api/v1/claims", headers=inv1_headers).get_json()
    assert [c["id"] for c in inv1_list["claims"]] == [c1["id"]]
    assert client.get(f"/api/v1/claims/{c2['id']}", headers=inv1_headers).status_code == 403
    assert client.get(f"/api/v1/claims/{c1['id']}", headers=inv1_headers).status_code == 200

    # Valid status transition by Admin: submitted -> under_review
    t1 = client.post(
        f"/api/v1/claims/{c1['id']}/status",
        headers=admin_headers,
        json={"new_status": "under_review", "reason": "Assigned for initial review"},
    )
    assert t1.status_code == 200
    assert t1.get_json()["claim"]["status"] == "under_review"

    # Investigator cannot transition to 'approved' (Admin-only adjudication)
    inv_bad_status = client.post(
        f"/api/v1/claims/{c1['id']}/status",
        headers=inv1_headers,
        json={"new_status": "approved", "reason": "Attempting approval"},
    )
    assert inv_bad_status.status_code == 400

    # Investigator CAN transition assigned claim under_review -> flagged
    inv_ok_status = client.post(
        f"/api/v1/claims/{c1['id']}/status",
        headers=inv1_headers,
        json={"new_status": "flagged", "reason": "Suspicious ICU charges"},
    )
    assert inv_ok_status.status_code == 200
    assert len(inv_ok_status.get_json()["claim"]["status_history"]) == 3

    # Reassign c1 from inv1 to inv2; inv1 loses access, inv2 gains access
    reassign = client.post(
        f"/api/v1/claims/{c1['id']}/assign",
        headers=admin_headers,
        json={"investigator_id": ctx["inv2_id"], "priority": "critical"},
    )
    assert reassign.status_code == 200
    assert client.get(f"/api/v1/claims/{c1['id']}", headers=inv1_headers).status_code == 403
    assert client.get(f"/api/v1/claims/{c1['id']}", headers=inv2_headers).status_code == 200

    # Sub-resource endpoints work
    assert client.get(f"/api/v1/claims/{c1['id']}/history", headers=admin_headers).status_code == 200
    assert client.get(f"/api/v1/claims/{c1['id']}/items", headers=admin_headers).status_code == 200
    assert client.get(f"/api/v1/claims/{c1['id']}/documents", headers=admin_headers).status_code == 200

    # Verify audit logs captured operations
    with app.app_context():
        actions = {log.action for log in AuditLog.query.all()}
        assert "claim.created" in actions
        assert "claim.updated" in actions
        assert "claim.status_updated" in actions
        assert "claim.assigned" in actions
        assert "claim.reassigned" in actions
