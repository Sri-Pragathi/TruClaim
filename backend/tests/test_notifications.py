"""Backend tests for TruClaim Phase 19 Intelligent Notifications & Alerts."""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal
import json

from flask import Flask
from flask.testing import FlaskClient

from app.auth.security import create_access_token, hash_password
from app.extensions import db
from app.models import (
    Hospital,
    HospitalizationClaim,
    InsurancePolicy,
    Investigation,
    Notification,
    Patient,
    User,
)
from app.services.notification_service import (
    create_notification,
    notify_claim_risk_detected,
    notify_document_inconsistencies,
    notify_graph_high_risk_findings,
)


def _seed_users_and_claim(app: Flask) -> dict[str, object]:
    with app.app_context():
        admin = User(
            full_name="Admin User",
            email="admin-notif@truclaim.test",
            password_hash=hash_password("StrongPass123!"),
            role="admin",
            is_active=True,
        )
        inv_a = User(
            full_name="Investigator A",
            email="inv-a-notif@truclaim.test",
            password_hash=hash_password("StrongPass123!"),
            role="investigator",
            is_active=True,
        )
        inv_b = User(
            full_name="Investigator B",
            email="inv-b-notif@truclaim.test",
            password_hash=hash_password("StrongPass123!"),
            role="investigator",
            is_active=True,
        )
        db.session.add_all([admin, inv_a, inv_b])
        db.session.flush()

        patient = Patient(
            external_patient_ref="PAT-N19-001",
            age_band="45-54",
            gender="F",
            region="South",
        )
        hospital = Hospital(
            hospital_code="HOSP-N19",
            name="Metro General",
            facility_type="acute_care",
            city="Austin",
            region="South",
        )
        db.session.add_all([patient, hospital])
        db.session.flush()

        policy = InsurancePolicy(
            policy_number="POL-N19-001",
            patient_id=patient.id,
            insurer_name="TruHealth",
            plan_type="Gold Inpatient",
            coverage_limit=Decimal("250000.00"),
            deductible_amount=Decimal("1000.00"),
            effective_from=date(2025, 1, 1),
            effective_to=date(2026, 12, 31),
        )
        db.session.add(policy)
        db.session.flush()

        claim = HospitalizationClaim(
            claim_number="CLM-N19-0001",
            patient_id=patient.id,
            hospital_id=hospital.id,
            policy_id=policy.id,
            admission_date=datetime(2026, 1, 10, tzinfo=timezone.utc),
            discharge_date=datetime(2026, 1, 15, tzinfo=timezone.utc),
            length_of_stay_days=5,
            primary_diagnosis_code="J18.9",
            total_billed_amount=Decimal("45000.00"),
            status="under_review",
        )
        db.session.add(claim)
        db.session.flush()

        investigation = Investigation(
            claim_id=claim.id,
            assigned_investigator_id=inv_a.id,
            status="in_progress",
            priority="high",
        )
        db.session.add(investigation)
        db.session.commit()

        admin_token, _ = create_access_token(admin)
        inv_a_token, _ = create_access_token(inv_a)
        inv_b_token, _ = create_access_token(inv_b)

        return {
            "admin_id": admin.id,
            "inv_a_id": inv_a.id,
            "inv_b_id": inv_b.id,
            "claim_id": claim.id,
            "admin_token": admin_token,
            "inv_a_token": inv_a_token,
            "inv_b_token": inv_b_token,
        }


def test_deduplication_and_noise_suppression(app: Flask) -> None:
    ctx = _seed_users_and_claim(app)
    with app.app_context():
        claim = db.session.get(HospitalizationClaim, ctx["claim_id"])
        assert claim is not None

        # Low & Medium risk should not generate notifications
        low = notify_claim_risk_detected(claim, risk_category="Low", overall_score=15.0)
        med = notify_claim_risk_detected(claim, risk_category="Medium", overall_score=40.0)
        assert low == []
        assert med == []

        # High risk notifies admin + assigned investigator A (not B)
        high_first = notify_claim_risk_detected(
            claim, risk_category="High", overall_score=78.5
        )
        assert len(high_first) == 2

        # Repeated emission with same dedup_key does not create duplicates
        notify_claim_risk_detected(claim, risk_category="High", overall_score=78.5)
        assert Notification.query.count() == 2

        # Document inconsistency & graph alerts
        notify_document_inconsistencies(
            claim, inconsistency_count=2, max_severity="Critical"
        )
        notify_graph_high_risk_findings(run_key="RUN-01", high_critical_count=3)
        # Admin gets doc inconsistency (1) + graph (1); Inv A gets doc inconsistency (1)
        assert Notification.query.count() == 5


def test_notification_apis_filters_isolation_and_sse(
    app: Flask, client: FlaskClient
) -> None:
    ctx = _seed_users_and_claim(app)
    with app.app_context():
        n1 = create_notification(
            recipient_id=ctx["inv_a_id"],
            notification_type="claim_critical_risk",
            severity="Critical",
            title="Critical Claim Alert",
            message="Claim flagged Critical.",
            claim_id=ctx["claim_id"],
            target_url=f"/claims/{ctx['claim_id']}",
            dedup_key="test-crit-1",
            commit=True,
        )
        n2 = create_notification(
            recipient_id=ctx["inv_a_id"],
            notification_type="investigation_assigned",
            severity="Informational",
            title="Assigned Investigation",
            message="You were assigned.",
            dedup_key="test-info-1",
            commit=True,
        )
        n1_id = n1.id
        n2_id = n2.id

    inv_a_headers = {"Authorization": f"Bearer {ctx['inv_a_token']}"}
    inv_b_headers = {"Authorization": f"Bearer {ctx['inv_b_token']}"}

    # Unauthenticated SSE rejected
    assert client.get("/api/v1/notifications/stream").status_code == 401

    # Investigator A sees 2 unread notifications
    res = client.get("/api/v1/notifications", headers=inv_a_headers)
    assert res.status_code == 200
    data = res.get_json()
    assert data["unread_count"] == 2
    assert len(data["items"]) == 2

    # Severity filter
    crit_res = client.get(
        "/api/v1/notifications?severity=Critical", headers=inv_a_headers
    )
    assert crit_res.status_code == 200
    assert len(crit_res.get_json()["items"]) == 1

    # Cross-user isolation: Investigator B sees 0 and cannot read/dismiss A's alert
    b_list = client.get("/api/v1/notifications", headers=inv_b_headers)
    assert b_list.status_code == 200
    assert b_list.get_json()["items"] == []
    assert (
        client.post(f"/api/v1/notifications/{n1_id}/read", headers=inv_b_headers).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/v1/notifications/{n1_id}/dismiss", headers=inv_b_headers
        ).status_code
        == 404
    )

    # Mark single notification read
    read_res = client.post(
        f"/api/v1/notifications/{n1_id}/read", headers=inv_a_headers
    )
    assert read_res.status_code == 200
    assert read_res.get_json()["is_read"] is True

    # Filter unread only -> 1 item (n2)
    unread_res = client.get(
        "/api/v1/notifications?status=unread", headers=inv_a_headers
    )
    assert unread_res.status_code == 200
    assert len(unread_res.get_json()["items"]) == 1
    assert unread_res.get_json()["items"][0]["id"] == n2_id

    # Mark all read
    all_read = client.post("/api/v1/notifications/read-all", headers=inv_a_headers)
    assert all_read.status_code == 200
    assert all_read.get_json()["marked_read"] == 1

    # Soft dismiss
    dismiss_res = client.post(
        f"/api/v1/notifications/{n2_id}/dismiss", headers=inv_a_headers
    )
    assert dismiss_res.status_code == 200
    after_dismiss = client.get("/api/v1/notifications", headers=inv_a_headers)
    assert len(after_dismiss.get_json()["items"]) == 1

    # SSE stream returns authenticated user snapshot
    sse_res = client.get("/api/v1/notifications/stream", headers=inv_a_headers)
    assert sse_res.status_code == 200
    assert "text/event-stream" in sse_res.content_type
    body = sse_res.get_data(as_text=True)
    assert "event: notifications" in body
    data_line = [ln for ln in body.splitlines() if ln.startswith("data: ")][0]
    parsed = json.loads(data_line[6:])
    assert parsed["unread_count"] == 0
    assert len(parsed["items"]) == 1
