"""Comprehensive tests for Phase 15 Investigation Workflow, Evidence, Findings, Notes, Notifications, and Reports."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal
import io
from pathlib import Path

from flask import Flask
from flask.testing import FlaskClient

from app.auth.security import create_access_token, hash_password
from app.extensions import db
from app.models import (
    AuditLog,
    Hospital,
    HospitalizationClaim,
    Notification,
    Patient,
    User,
)


def _make_user(app: Flask, *, email: str, role: str) -> tuple[int, str]:
    with app.app_context():
        u = User(
            full_name=f"{role.title()} Workflow",
            email=email,
            password_hash=hash_password("StrongPass123!"),
            role=role,
            is_active=True,
        )
        db.session.add(u)
        db.session.commit()
        token, _ = create_access_token(u)
        return u.id, token


def _seed_claim(app: Flask) -> int:
    with app.app_context():
        now = datetime.now(timezone.utc)
        patient = Patient(
            external_patient_ref="SYN-INV-PAT-1",
            age_band="45-54",
            gender="F",
            region="South",
        )
        hospital = Hospital(
            hospital_code="HOSP-INV-1",
            name="Oakridge Inpatient Center",
            facility_type="General",
            city="Dallas",
            region="South",
        )
        db.session.add_all([patient, hospital])
        db.session.flush()

        claim = HospitalizationClaim(
            claim_number="CLM-INV-7701",
            patient_id=patient.id,
            hospital_id=hospital.id,
            admission_date=now - timedelta(days=6),
            discharge_date=now - timedelta(days=2),
            length_of_stay_days=4,
            admission_type="emergency",
            primary_diagnosis_code="K35.80",
            total_billed_amount=Decimal("31200.00"),
            status="flagged",
            is_synthetic=True,
        )
        db.session.add(claim)
        db.session.commit()
        return claim.id


def test_investigation_lifecycle_evidence_findings_notes_notifications_and_reports(
    app: Flask, client: FlaskClient, monkeypatch, tmp_path: Path
) -> None:
    _admin_id, admin_tok = _make_user(app, email="wf-admin@truclaim.org", role="admin")
    inv1_id, inv1_tok = _make_user(app, email="wf-inv1@truclaim.org", role="investigator")
    inv2_id, inv2_tok = _make_user(app, email="wf-inv2@truclaim.org", role="investigator")
    claim_id = _seed_claim(app)

    import app.services.investigation_service as inv_svc

    monkeypatch.setattr(inv_svc, "DEFAULT_EVIDENCE_UPLOADS_DIR", tmp_path)

    # 1. Admin opens overdue investigation assigned to inv1
    past_due = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat()
    r_create = client.post(
        "/api/v1/investigations",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={
            "claim_id": claim_id,
            "priority": "high",
            "due_date": past_due,
            "assigned_investigator_id": inv1_id,
        },
    )
    assert r_create.status_code == 201
    inv_data = r_create.get_json()
    inv_id = inv_data["id"]
    assert inv_data["status"] == "assigned"
    assert inv_data["is_overdue"] is True

    # 2. Inv1 receives assignment notification & can mark it read
    r_notif = client.get(
        "/api/v1/notifications",
        headers={"Authorization": f"Bearer {inv1_tok}"},
    )
    assert r_notif.status_code == 200
    assert r_notif.get_json()["unread_count"] == 1
    notif_id = r_notif.get_json()["items"][0]["id"]
    r_read = client.post(
        f"/api/v1/notifications/{notif_id}/read",
        headers={"Authorization": f"Bearer {inv1_tok}"},
    )
    assert r_read.status_code == 200
    assert r_read.get_json()["is_read"] is True

    # 3. Unassigned investigator (inv2) blocked from inv1's case (403)
    r_iso = client.get(
        f"/api/v1/investigations/{inv_id}",
        headers={"Authorization": f"Bearer {inv2_tok}"},
    )
    assert r_iso.status_code == 403

    # 4. Invalid lifecycle transition rejected (assigned -> completed directly is invalid)
    r_bad_trans = client.post(
        f"/api/v1/investigations/{inv_id}/status",
        headers={"Authorization": f"Bearer {inv1_tok}"},
        json={"status": "completed", "completion_summary": "Premature"},
    )
    assert r_bad_trans.status_code == 400

    # Valid transition: assigned -> in_progress
    r_prog = client.post(
        f"/api/v1/investigations/{inv_id}/status",
        headers={"Authorization": f"Bearer {inv1_tok}"},
        json={"status": "in_progress", "reason": "Starting review"},
    )
    assert r_prog.status_code == 200
    assert r_prog.get_json()["status"] == "in_progress"

    # 5. Evidence upload, duplicate check, versioning, and review
    r_ev1 = client.post(
        f"/api/v1/investigations/{inv_id}/evidence",
        headers={"Authorization": f"Bearer {inv1_tok}"},
        data={
            "evidence_type": "billing",
            "title": "Itemized Billing Audit Extract",
            "summary": "Billing extract showing duplicate ICU line.",
            "file": (io.BytesIO(b"evidence-v1-content"), "audit.txt", "text/plain"),
        },
        content_type="multipart/form-data",
    )
    assert r_ev1.status_code == 201
    ev1 = r_ev1.get_json()
    assert ev1["version"] == 1
    assert ev1["evidence_status"] == "collected"
    assert ev1["is_verified"] is False

    # Duplicate file rejected (409)
    r_ev_dup = client.post(
        f"/api/v1/investigations/{inv_id}/evidence",
        headers={"Authorization": f"Bearer {inv1_tok}"},
        data={
            "evidence_type": "billing",
            "title": "Duplicate",
            "summary": "Dup",
            "file": (io.BytesIO(b"evidence-v1-content"), "audit2.txt", "text/plain"),
        },
        content_type="multipart/form-data",
    )
    assert r_ev_dup.status_code == 409

    # Version 2 preserves v1
    r_ev2 = client.post(
        f"/api/v1/investigations/{inv_id}/evidence",
        headers={"Authorization": f"Bearer {inv1_tok}"},
        data={
            "evidence_type": "billing",
            "title": "Itemized Billing Audit Extract",
            "summary": "Updated extract with page numbers.",
            "parent_evidence_id": str(ev1["id"]),
            "file": (io.BytesIO(b"evidence-v2-content"), "audit_v2.txt", "text/plain"),
        },
        content_type="multipart/form-data",
    )
    assert r_ev2.status_code == 201
    assert r_ev2.get_json()["version"] == 2

    # Review evidence -> verified
    r_ev_rev = client.post(
        f"/api/v1/investigations/{inv_id}/evidence/{ev1['id']}/review",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={"evidence_status": "verified", "review_note": "Matches claim billing file"},
    )
    assert r_ev_rev.status_code == 200
    assert r_ev_rev.get_json()["is_verified"] is True

    # 6. Finding requires supporting_evidence_ids; Admin confirms with reason
    r_f_bad = client.post(
        f"/api/v1/investigations/{inv_id}/findings",
        headers={"Authorization": f"Bearer {inv1_tok}"},
        json={
            "title": "Missing Evidence Finding",
            "finding_category": "billing",
            "severity": "High",
            "disposition": "concern",
            "rationale": "Test",
            "supporting_evidence_ids": [],
        },
    )
    assert r_f_bad.status_code == 400

    r_f1 = client.post(
        f"/api/v1/investigations/{inv_id}/findings",
        headers={"Authorization": f"Bearer {inv1_tok}"},
        json={
            "title": "Confirmed Duplicate ICU Charge",
            "finding_category": "duplicate_billing",
            "severity": "High",
            "disposition": "substantiated_concern",
            "rationale": "Verified against billing extract v1.",
            "supporting_evidence_ids": [ev1["id"]],
            "submit_for_review": True,
        },
    )
    assert r_f1.status_code == 201
    finding_id = r_f1.get_json()["id"]

    # Investigator cannot confirm formal finding (Admin only)
    r_f_forbid = client.post(
        f"/api/v1/investigations/{inv_id}/findings/{finding_id}/review",
        headers={"Authorization": f"Bearer {inv1_tok}"},
        json={"finding_status": "confirmed", "review_reason": "Self-confirm"},
    )
    assert r_f_forbid.status_code == 403

    r_f_conf = client.post(
        f"/api/v1/investigations/{inv_id}/findings/{finding_id}/review",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={"finding_status": "confirmed", "review_reason": "Supported by verified evidence"},
    )
    assert r_f_conf.status_code == 200
    assert r_f_conf.get_json()["finding_status"] == "confirmed"

    # 7. Immutable note revisions
    r_n1 = client.post(
        f"/api/v1/investigations/{inv_id}/notes",
        headers={"Authorization": f"Bearer {inv1_tok}"},
        json={"content": "Initial note", "is_internal": True},
    )
    assert r_n1.status_code == 201
    r_n2 = client.post(
        f"/api/v1/investigations/{inv_id}/notes",
        headers={"Authorization": f"Bearer {inv1_tok}"},
        json={"content": "Revised note", "parent_note_id": r_n1.get_json()["id"]},
    )
    assert r_n2.status_code == 201
    assert r_n2.get_json()["revision_number"] == 2

    # 8. Closing requires completion_summary; investigator cannot reopen closed investigation
    r_close_no_sum = client.post(
        f"/api/v1/investigations/{inv_id}/status",
        headers={"Authorization": f"Bearer {inv1_tok}"},
        json={"status": "completed"},
    )
    assert r_close_no_sum.status_code == 400

    r_comp = client.post(
        f"/api/v1/investigations/{inv_id}/status",
        headers={"Authorization": f"Bearer {inv1_tok}"},
        json={"status": "completed", "completion_summary": "Billing review completed."},
    )
    assert r_comp.status_code == 200
    r_close = client.post(
        f"/api/v1/investigations/{inv_id}/status",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={"status": "closed"},
    )
    assert r_close.status_code == 200

    r_reopen_inv = client.post(
        f"/api/v1/investigations/{inv_id}/status",
        headers={"Authorization": f"Bearer {inv1_tok}"},
        json={"status": "under_review", "reason": "Reopen"},
    )
    assert r_reopen_inv.status_code == 403

    # 9. Report JSON & PDF export + Admin workload
    r_rep = client.get(
        f"/api/v1/investigations/{inv_id}/report",
        headers={"Authorization": f"Bearer {inv1_tok}"},
    )
    assert r_rep.status_code == 200
    assert len(r_rep.get_json()["verified_evidence"]) == 1
    assert len(r_rep.get_json()["findings"]) == 1

    r_pdf = client.get(
        f"/api/v1/investigations/{inv_id}/report/pdf",
        headers={"Authorization": f"Bearer {inv1_tok}"},
    )
    assert r_pdf.status_code == 200
    assert r_pdf.data.startswith(b"%PDF-")

    r_wl = client.get(
        "/api/v1/investigations/workload",
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert r_wl.status_code == 200
    assert len(r_wl.get_json()["investigators"]) >= 2

    with app.app_context():
        assert Notification.query.filter_by(recipient_id=inv1_id).count() >= 2
        assert AuditLog.query.filter_by(action="investigation.finding_reviewed").count() == 1
