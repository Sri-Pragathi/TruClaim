"""Security hardening, rate limiting, upload signature, and header tests (Phase 23)."""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal
import io
import logging

from flask import Flask
from flask.testing import FlaskClient

from app.auth.security import create_access_token, hash_password
from app.extensions import db
from app.models import (
    Hospital,
    HospitalizationClaim,
    InsurancePolicy,
    Investigation,
    Patient,
    User,
)
from app.services.reporting_exporters import sanitize_csv_cell
from app.utils.logging import StructuredFormatter
from app.utils.rate_limiter import reset_rate_limiter


def _seed_sec_env(app: Flask) -> dict[str, object]:
    with app.app_context():
        inv_a = User(
            full_name="Investigator A",
            email="inv-a-s23@truclaim.test",
            password_hash=hash_password("StrongPass123!"),
            role="investigator",
            is_active=True,
        )
        inv_b = User(
            full_name="Investigator B",
            email="inv-b-s23@truclaim.test",
            password_hash=hash_password("StrongPass123!"),
            role="investigator",
            is_active=True,
        )
        db.session.add_all([inv_a, inv_b])
        db.session.flush()

        p = Patient(external_patient_ref="PAT-S23", age_band="45-54", gender="F", region="East")
        h = Hospital(hospital_code="HOSP-S23", name="Metro Care", facility_type="acute_care", city="NYC", region="East")
        db.session.add_all([p, h])
        db.session.flush()

        pol = InsurancePolicy(
            policy_number="POL-S23",
            patient_id=p.id,
            insurer_name="TruHealth",
            plan_type="Gold",
            coverage_limit=Decimal("200000.00"),
            deductible_amount=Decimal("500.00"),
            effective_from=date(2025, 1, 1),
            effective_to=date(2026, 12, 31),
        )
        db.session.add(pol)
        db.session.flush()

        claim = HospitalizationClaim(
            claim_number="CLM-S23-001",
            patient_id=p.id,
            hospital_id=h.id,
            policy_id=pol.id,
            admission_date=datetime(2026, 1, 5, tzinfo=timezone.utc),
            discharge_date=datetime(2026, 1, 9, tzinfo=timezone.utc),
            length_of_stay_days=4,
            primary_diagnosis_code="J18.9",
            total_billed_amount=Decimal("25000.00"),
            status="under_review",
        )
        db.session.add(claim)
        db.session.flush()

        db.session.add(
            Investigation(claim_id=claim.id, assigned_investigator_id=inv_a.id, status="in_progress", priority="high")
        )
        db.session.commit()

        tok_a, _ = create_access_token(inv_a)
        tok_b, _ = create_access_token(inv_b)
        return {"claim_id": claim.id, "tok_a": tok_a, "tok_b": tok_b}


def test_security_headers_and_log_secret_redaction(app: Flask, client: FlaskClient) -> None:
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    assert res.headers.get("X-Content-Type-Options") == "nosniff"
    assert res.headers.get("X-Frame-Options") == "DENY"
    assert res.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
    assert "no-store" in (res.headers.get("Cache-Control") or "")

    fmt = StructuredFormatter()
    rec = logging.LogRecord(
        name="test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="Failed auth with Bearer abc.def.ghi and AIzaSyFakeSecretKey1234567890abcdef and password=MySecret1!",
        args=(),
        exc_info=None,
    )
    rendered = fmt.format(rec)
    assert "abc.def.ghi" not in rendered
    assert "AIzaSyFakeSecretKey" not in rendered
    assert "MySecret1!" not in rendered
    assert "[REDACTED]" in rendered

    assert sanitize_csv_cell("=CMD|' /C calc'!A0").startswith("'")
    assert sanitize_csv_cell("+1+1").startswith("'")


def test_upload_signature_validation_idor_and_rate_limiting(
    app: Flask, client: FlaskClient, tmp_path
) -> None:
    ctx = _seed_sec_env(app)
    cid = ctx["claim_id"]
    headers_a = {"Authorization": f"Bearer {ctx['tok_a']}"}
    headers_b = {"Authorization": f"Bearer {ctx['tok_b']}"}

    # 1. Spoofed PDF signature (executable MZ header) rejected
    spoof_res = client.post(
        f"/api/v1/claims/{cid}/documents",
        headers=headers_a,
        data={
            "document_type": "itemized_bill",
            "file": (io.BytesIO(b"MZ\x90\x00not-a-pdf"), "evil.pdf", "application/pdf"),
        },
        content_type="multipart/form-data",
    )
    assert spoof_res.status_code == 400
    assert "signature" in spoof_res.get_json()["error"].lower()

    # 2. Extension vs MIME mismatch rejected
    mismatch_res = client.post(
        f"/api/v1/claims/{cid}/documents",
        headers=headers_a,
        data={
            "document_type": "itemized_bill",
            "file": (io.BytesIO(b"%PDF-1.4\nvalid"), "bill.png", "application/pdf"),
        },
        content_type="multipart/form-data",
    )
    assert mismatch_res.status_code == 400

    # 3. Valid PDF upload succeeds & Investigator B is blocked from downloading it (IDOR)
    app.config["UPLOAD_FOLDER"] = str(tmp_path)
    valid_res = client.post(
        f"/api/v1/claims/{cid}/documents",
        headers=headers_a,
        data={
            "document_type": "itemized_bill",
            "file": (io.BytesIO(b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF"), "../../bill.pdf", "application/pdf"),
        },
        content_type="multipart/form-data",
    )
    assert valid_res.status_code == 201
    doc_id = valid_res.get_json()["id"]
    assert ".." not in valid_res.get_json()["original_filename"]

    # Cross-investigator download blocked (403)
    idor_dl = client.get(f"/api/v1/claims/{cid}/documents/{doc_id}/file", headers=headers_b)
    assert idor_dl.status_code == 403

    # 4. Rate limiting returns 429 + Retry-After
    reset_rate_limiter()
    app.config["RATE_LIMIT_IN_TESTING"] = True
    try:
        for _ in range(15):
            client.post(
                "/api/v1/auth/login",
                json={"email": "inv-a-s23@truclaim.test", "password": "wrong"},
            )
        blocked = client.post(
            "/api/v1/auth/login",
            json={"email": "inv-a-s23@truclaim.test", "password": "wrong"},
        )
        assert blocked.status_code == 429
        assert blocked.headers.get("Retry-After") is not None
    finally:
        app.config["RATE_LIMIT_IN_TESTING"] = False
        reset_rate_limiter()
