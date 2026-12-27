"""Comprehensive tests for Phase 13 Document Intelligence (OCR, Privacy Gate, Gemini, Comparison)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal
import io
from pathlib import Path

import fitz  # PyMuPDF
from flask import Flask
from flask.testing import FlaskClient
from PIL import Image, ImageDraw

from app.auth.security import create_access_token, hash_password
from app.engines.documents import (
    PrivacyGateConfig,
    sanitize_text_for_external_ai,
)
from app.extensions import db
from app.models import (
    AuditLog,
    ClaimDocument,
    DocumentInconsistency,
    ExtractedField,
    Hospital,
    HospitalizationClaim,
    Investigation,
    Patient,
    User,
)
from app.services.ai import GeminiProvider, StructuredDocumentExtraction
from app.services.ai.schemas import (
    BillingExtractionSection,
    BillingLineItemExtraction,
    ExtractedFieldValue,
    HospitalizationExtractionSection,
    PatientExtractionSection,
)


def _make_user(app: Flask, *, email: str, role: str) -> tuple[int, str]:
    with app.app_context():
        u = User(
            full_name=f"{role.title()} Doc",
            email=email,
            password_hash=hash_password("StrongPass123!"),
            role=role,
            is_active=True,
        )
        db.session.add(u)
        db.session.commit()
        token, _ = create_access_token(u)
        return u.id, token


def _seed_claim(app: Flask, *, assigned_to_id: int | None = None) -> int:
    with app.app_context():
        now = datetime.now(timezone.utc)
        patient = Patient(
            external_patient_ref="SYN-DOC-PAT-1",
            age_band="55-64",
            gender="F",
            region="Midwest",
        )
        hospital = Hospital(
            hospital_code="HOSP-DOC-1",
            name="Metro Mercy Medical Center",
            facility_type="General",
            city="Chicago",
            region="Midwest",
        )
        db.session.add_all([patient, hospital])
        db.session.flush()

        claim = HospitalizationClaim(
            claim_number="CLM-DOC-1001",
            patient_id=patient.id,
            hospital_id=hospital.id,
            admission_date=now - timedelta(days=5),
            discharge_date=now - timedelta(days=1),
            length_of_stay_days=4,
            admission_type="emergency",
            primary_diagnosis_code="J18.9",
            total_billed_amount=Decimal("24500.00"),
            status="under_review",
            is_synthetic=True,
        )
        db.session.add(claim)
        db.session.flush()

        if assigned_to_id is not None:
            db.session.add(
                Investigation(
                    claim_id=claim.id,
                    assigned_investigator_id=assigned_to_id,
                    status="open",
                    priority="medium",
                )
            )
        db.session.commit()
        return claim.id


def _make_multipage_pdf_bytes(pages_text: list[str]) -> bytes:
    doc = fitz.open()
    for text in pages_text:
        page = doc.new_page()
        page.insert_text((72, 72), text, fontsize=11)
    data = doc.tobytes()
    doc.close()
    return data


def _make_png_bytes(text: str) -> bytes:
    img = Image.new("RGB", (600, 140), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.text((20, 45), text, fill=(0, 0, 0))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_privacy_redaction_and_gate_enforcement() -> None:
    raw = (
        "Patient Name: Jane Synthetic\n"
        "SSN: 123-45-6789\n"
        "Email: jane@example.org\n"
        "Phone: (555) 234-5678\n"
        "Address: 742 Evergreen Terrace Street\n"
        "DOB: 1965-04-12\n"
        "MRN: MRN-99881\n"
        "Hospital: Metro Mercy Medical Center\n"
        "Total Billed: $24,500.00"
    )
    res = sanitize_text_for_external_ai(raw)
    assert res.gate_passed is True
    assert res.redaction_count >= 6
    assert "123-45-6789" not in res.sanitized_text
    assert "jane@example.org" not in res.sanitized_text
    assert "Jane Synthetic" not in res.sanitized_text
    assert "[REDACTED_SSN]" in res.sanitized_text
    assert "Metro Mercy Medical Center" in res.sanitized_text

    blocked = sanitize_text_for_external_ai(
        raw,
        config=PrivacyGateConfig(allow_external_ai=False),
    )
    assert blocked.gate_passed is False
    assert "disabled" in (blocked.blocked_reason or "").lower()


def test_gemini_provider_missing_key_and_safe_config() -> None:
    provider = GeminiProvider(api_key="", model_name="gemini-3.6-flash")
    status = provider.configuration_status()
    assert status["configured"] is False
    assert status["model"] == "gemini-3.6-flash"
    assert "api_key" not in status

    try:
        provider.extract_structured_document(
            sanitized_text="[Page 1]\nTotal: $1000",
            document_type="itemized_bill",
        )
        assert False, "Expected AIProviderError when key is missing"
    except Exception as exc:
        assert "GEMINI_API_KEY" in str(exc)


def test_upload_multipage_ocr_gemini_verification_compare_and_rbac(
    app: Flask, client: FlaskClient, monkeypatch, tmp_path: Path
) -> None:
    _admin_id, admin_tok = _make_user(app, email="doc-admin@truclaim.org", role="admin")
    inv1_id, inv1_tok = _make_user(app, email="doc-inv1@truclaim.org", role="investigator")
    _inv2_id, inv2_tok = _make_user(app, email="doc-inv2@truclaim.org", role="investigator")
    claim_id = _seed_claim(app, assigned_to_id=inv1_id)

    # Redirect uploads directory to pytest tmp_path
    import app.services.document_service as doc_svc

    monkeypatch.setattr(doc_svc, "DEFAULT_UPLOADS_DIR", tmp_path)

    # 1. Invalid extension rejected
    r_bad = client.post(
        f"/api/v1/claims/{claim_id}/documents",
        headers={"Authorization": f"Bearer {inv1_tok}"},
        data={
            "document_type": "other",
            "file": (io.BytesIO(b"hello"), "malware.exe", "application/octet-stream"),
        },
        content_type="multipart/form-data",
    )
    assert r_bad.status_code == 400

    # 2. Unassigned investigator blocked (403)
    pdf1 = _make_multipage_pdf_bytes(
        [
            "Discharge Summary\nPatient Reference: SYN-DOC-PAT-1\nHospital: Metro Mercy Medical Center\nAdmission Date: 2026-12-20",
            "Page 2 Clinical Notes\nDischarge Date: 2026-12-24\nDiagnosis: J18.9",
        ]
    )
    r_forbid = client.post(
        f"/api/v1/claims/{claim_id}/documents",
        headers={"Authorization": f"Bearer {inv2_tok}"},
        data={
            "document_type": "discharge_summary",
            "file": (io.BytesIO(pdf1), "discharge.pdf", "application/pdf"),
        },
        content_type="multipart/form-data",
    )
    assert r_forbid.status_code == 403

    # 3. Upload Discharge Summary PDF & duplicate check
    r_up1 = client.post(
        f"/api/v1/claims/{claim_id}/documents",
        headers={"Authorization": f"Bearer {inv1_tok}"},
        data={
            "document_type": "discharge_summary",
            "file": (io.BytesIO(pdf1), "discharge.pdf", "application/pdf"),
        },
        content_type="multipart/form-data",
    )
    assert r_up1.status_code == 201
    doc1_id = r_up1.get_json()["id"]

    r_dup = client.post(
        f"/api/v1/claims/{claim_id}/documents",
        headers={"Authorization": f"Bearer {inv1_tok}"},
        data={
            "document_type": "discharge_summary",
            "file": (io.BytesIO(pdf1), "discharge_copy.pdf", "application/pdf"),
        },
        content_type="multipart/form-data",
    )
    assert r_dup.status_code == 409

    # 4. Upload synthetic PNG bill and run OCR
    png_bytes = _make_png_bytes("Itemized Bill Total $31000.00")
    r_up2 = client.post(
        f"/api/v1/claims/{claim_id}/documents",
        headers={"Authorization": f"Bearer {inv1_tok}"},
        data={
            "document_type": "itemized_bill",
            "file": (io.BytesIO(png_bytes), "bill.png", "image/png"),
        },
        content_type="multipart/form-data",
    )
    assert r_up2.status_code == 201
    doc2_id = r_up2.get_json()["id"]

    r_ocr1 = client.post(
        f"/api/v1/claims/{claim_id}/documents/{doc1_id}/ocr",
        headers={"Authorization": f"Bearer {inv1_tok}"},
    )
    assert r_ocr1.status_code == 200
    assert r_ocr1.get_json()["page_count"] == 2
    assert r_ocr1.get_json()["processing_status"] == "ocr_completed"

    r_ocr2 = client.post(
        f"/api/v1/claims/{claim_id}/documents/{doc2_id}/ocr",
        headers={"Authorization": f"Bearer {inv1_tok}"},
    )
    assert r_ocr2.status_code == 200
    assert r_ocr2.get_json()["page_count"] == 1

    # 5. Mock Gemini extraction for doc1 and doc2 (conflicting admission_date + duplicate charge + billing total mismatch)
    def fake_extract(self, *, sanitized_text: str, document_type: str) -> StructuredDocumentExtraction:
        if document_type == "discharge_summary":
            return StructuredDocumentExtraction(
                detected_document_type="discharge_summary",
                patient=PatientExtractionSection(
                    patient_reference=ExtractedFieldValue(value="SYN-DOC-PAT-1", source_page=1, confidence=0.95),
                    admission_date=ExtractedFieldValue(value="2026-12-20", source_page=1, confidence=0.94),
                    discharge_date=ExtractedFieldValue(value="2026-12-24", source_page=2, confidence=0.93),
                ),
                hospitalization=HospitalizationExtractionSection(
                    hospital_name=ExtractedFieldValue(value="Metro Mercy Medical Center", source_page=1, confidence=0.96),
                    diagnosis=ExtractedFieldValue(value="J18.9", source_page=2, confidence=0.91),
                ),
            )
        return StructuredDocumentExtraction(
            detected_document_type="itemized_bill",
            patient=PatientExtractionSection(
                patient_reference=ExtractedFieldValue(value="SYN-DOC-PAT-1", source_page=1, confidence=0.92),
                admission_date=ExtractedFieldValue(value="2026-12-18", source_page=1, confidence=0.9),
            ),
            hospitalization=HospitalizationExtractionSection(
                hospital_name=ExtractedFieldValue(value="Harbor Surgical Center", source_page=1, confidence=0.89),
            ),
            billing=BillingExtractionSection(
                total_amount=ExtractedFieldValue(value="31000.00", source_page=1, confidence=0.95),
                line_items=[
                    BillingLineItemExtraction(description="ICU Daily Charge", amount="4500.00", source_page=1),
                    BillingLineItemExtraction(description="ICU Daily Charge", amount="4500.00", source_page=1),
                ],
            ),
        )

    monkeypatch.setattr(GeminiProvider, "extract_structured_document", fake_extract)
    monkeypatch.setenv("GEMINI_API_KEY", "test-mock-key-never-real")

    r_ext1 = client.post(
        f"/api/v1/claims/{claim_id}/documents/{doc1_id}/extract",
        headers={"Authorization": f"Bearer {inv1_tok}"},
    )
    assert r_ext1.status_code == 200
    fields1 = r_ext1.get_json()["fields"]
    assert any(f["field_name"] == "hospital_name" and f["verification_status"] == "pending" for f in fields1)

    r_ext2 = client.post(
        f"/api/v1/claims/{claim_id}/documents/{doc2_id}/extract",
        headers={"Authorization": f"Bearer {inv1_tok}"},
    )
    assert r_ext2.status_code == 200

    # 6. Verify & correct a field (audit trail preserved)
    hosp_field = next(f for f in fields1 if f["field_name"] == "hospital_name")
    r_ver = client.post(
        f"/api/v1/claims/{claim_id}/documents/fields/{hosp_field['id']}/verify",
        headers={"Authorization": f"Bearer {inv1_tok}"},
        json={"action": "verify"},
    )
    assert r_ver.status_code == 200
    assert r_ver.get_json()["verification_status"] == "verified"

    r_corr = client.patch(
        f"/api/v1/claims/{claim_id}/documents/fields/{hosp_field['id']}",
        headers={"Authorization": f"Bearer {inv1_tok}"},
        json={"corrected_value": "Metro Mercy Hospital", "reason": "Normalized facility suffix"},
    )
    assert r_corr.status_code == 200
    corr_data = r_corr.get_json()
    assert corr_data["verification_status"] == "corrected"
    assert corr_data["original_value"] == "Metro Mercy Medical Center"
    assert corr_data["extracted_value"] == "Metro Mercy Hospital"

    # 7. Cross-document comparison detects inconsistencies
    r_cmp = client.post(
        f"/api/v1/claims/{claim_id}/documents/compare",
        headers={"Authorization": f"Bearer {inv1_tok}"},
    )
    assert r_cmp.status_code == 200
    categories = {item["finding_category"] for item in r_cmp.get_json()["items"]}
    assert "conflicting_admission_date" in categories
    assert "hospital_identity_inconsistency" in categories
    assert "billing_total_discrepancy" in categories
    assert "duplicate_charge" in categories

    # Admin can mark document reviewed
    r_rev = client.post(
        f"/api/v1/claims/{claim_id}/documents/{doc1_id}/review",
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert r_rev.status_code == 200
    assert r_rev.get_json()["processing_status"] == "verified"

    with app.app_context():
        assert ClaimDocument.query.filter_by(claim_id=claim_id).count() == 2
        assert ExtractedField.query.count() > 0
        assert DocumentInconsistency.query.filter_by(claim_id=claim_id).count() >= 4
        assert AuditLog.query.filter_by(action="document.field_corrected").count() == 1
